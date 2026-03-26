import re
import logging
from typing import Dict, List, Any, Optional
from storage_clients.base_client import BaseStorageClient

logger = logging.getLogger(__name__)


class InfortrendClient(BaseStorageClient):
    """Client for Infortrend Storage"""
    
    def get_system_info(self) -> Optional[Dict[str, Any]]:
        """Get Infortrend system information"""
        try:
            # Try Infortrend specific commands first
            commands = [
                "ShowSys",
                "show system-information",
                "raidcmd showsys",
                "cat /etc/issue; hostname; uname -r"
            ]
            
            output = None
            for cmd in commands:
                logger.info(f"Trying Infortrend command: {cmd}")
                output = self.ssh.execute_command(cmd)
                if output and len(output.strip()) > 10:
                    logger.info(f"Command successful: {cmd}")
                    break
            
            if not output:
                logger.warning("No system info output received")
                return {
                    'version': 'Unknown',
                    'hostname': self.config['name'],
                    'status': 'online',
                    'storage_type': 'Infortrend'
                }
            
            return {
                'version': output.strip()[:200] if output else 'Unknown',
                'hostname': self.config['name'],
                'status': 'online',
                'storage_type': 'Infortrend'
            }
            
        except Exception as e:
            logger.error(f"Error getting Infortrend system info: {str(e)}")
            return {
                'version': f'Error: {str(e)}',
                'hostname': self.config['name'],
                'status': 'online',
                'storage_type': 'Infortrend'
            }

    
    def get_disk_info(self) -> Optional[Dict[str, Any]]:
        """Get disk information from Infortrend"""
        try:
            # Infortrend command to show disks
            output = self.ssh.execute_command("ShowPD")
            
            if not output:
                # Fallback to standard Linux commands if SSH to controller
                output = self.ssh.execute_command("lsblk -d -o NAME,SIZE,TYPE,STATE | grep disk")
            
            if not output:
                return {
                    'total_disks': 0,
                    'healthy_disks': 0,
                    'failed_disks': [],
                    'disks': [],
                    'disk_types': {}
                }
            
            disks = self._parse_infortrend_disks(output)
            failed_disks = [d for d in disks if d.get('state', '').lower() not in ['good', 'online', 'normal']]
            
            return {
                'total_disks': len(disks),
                'healthy_disks': len(disks) - len(failed_disks),
                'failed_disks': failed_disks,
                'disks': disks,
                'disk_types': self._categorize_disks(disks)
            }
            
        except Exception as e:
            logger.error(f"Error getting Infortrend disk info: {str(e)}")
            return None
    
    def get_aggregate_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get RAID/pool information from Infortrend"""
        try:
            # Show RAID sets
            output = self.ssh.execute_command("ShowLD")
            
            if not output:
                # Try alternative command
                output = self.ssh.execute_command("ShowRaidSet")
            
            if not output:
                return []
            
            aggregates = self._parse_infortrend_raids(output)
            logger.info(f"Parsed {len(aggregates)} Infortrend RAID sets")
            return aggregates
            
        except Exception as e:
            logger.error(f"Error getting Infortrend aggregate info: {str(e)}")
            return []
    
    def get_volume_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get volume/LUN information from Infortrend"""
        try:
            # Show logical drives/volumes
            output = self.ssh.execute_command("ShowLV")
            
            if not output:
                # Try alternative
                output = self.ssh.execute_command("ShowPartition")
            
            if not output:
                # Fallback to df if mounted
                output = self.ssh.execute_command("df -h")
                if output:
                    return self._parse_df_output(output)
                return []
            
            volumes = self._parse_infortrend_volumes(output)
            logger.info(f"Parsed {len(volumes)} Infortrend volumes")
            return volumes
            
        except Exception as e:
            logger.error(f"Error getting Infortrend volume info: {str(e)}")
            return []
    
    def _parse_infortrend_disks(self, output: str) -> List[Dict[str, Any]]:
        """Parse Infortrend disk output"""
        disks = []
        lines = output.strip().split('\n')
        
        # Skip header lines
        data_started = False
        for line in lines:
            if not data_started:
                if 'ID' in line or 'Slot' in line:
                    data_started = True
                continue
            
            if not line.strip() or line.startswith('-'):
                continue
            
            parts = line.split()
            if len(parts) >= 3:
                disks.append({
                    'name': parts[0],
                    'size': parts[1] if len(parts) > 1 else 'Unknown',
                    'type': parts[2] if len(parts) > 2 else 'DISK',
                    'state': parts[3] if len(parts) > 3 else 'good'
                })
        
        return disks
    
    def _parse_infortrend_raids(self, output: str) -> List[Dict[str, Any]]:
        """Parse Infortrend RAID set output"""
        raids = []
        lines = output.strip().split('\n')
        
        data_started = False
        for line in lines:
            if not data_started:
                if 'ID' in line or 'Name' in line:
                    data_started = True
                continue
            
            if not line.strip() or line.startswith('-'):
                continue
            
            parts = line.split()
            if len(parts) >= 4:
                name = parts[0]
                size = parts[1] if len(parts) > 1 else '0GB'
                # Try to extract usage info
                percent = 0
                available = size
                
                raids.append({
                    'name': name,
                    'size': size,
                    'available': available,
                    'used_percent': percent,
                    'state': parts[2] if len(parts) > 2 else 'online'
                })
        
        return raids
    
    def _parse_infortrend_volumes(self, output: str) -> List[Dict[str, Any]]:
        """Parse Infortrend volume/LUN output"""
        volumes = []
        lines = output.strip().split('\n')
        
        data_started = False
        for line in lines:
            if not data_started:
                if 'ID' in line or 'Name' in line or 'LUN' in line:
                    data_started = True
                continue
            
            if not line.strip() or line.startswith('-'):
                continue
            
            parts = line.split()
            if len(parts) >= 2:
                name = parts[0]
                size = parts[1] if len(parts) > 1 else '0GB'
                
                volumes.append({
                    'name': name,
                    'size': size,
                    'available': size,  # Infortrend may not show available directly
                    'used_percent': 0,  # May need to calculate separately
                    'state': parts[2] if len(parts) > 2 else 'online',
                    'vserver': 'default'
                })
        
        return volumes
    
    def _parse_df_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse standard df output as fallback"""
        volumes = []
        lines = output.strip().split('\n')
        
        for i, line in enumerate(lines):
            if i == 0:
                continue
            
            parts = line.split()
            if len(parts) >= 6:
                volumes.append({
                    'name': parts[5].replace('/', '_').strip('_') or 'root',
                    'size': parts[1],
                    'available': parts[3],
                    'used_percent': int(parts[4].replace('%', '')),
                    'state': 'online',
                    'vserver': parts[0]
                })
        
        return volumes
    
    def _categorize_disks(self, disks: List[Dict[str, Any]]) -> Dict[str, int]:
        """Categorize disks by type"""
        categories = {}
        for disk in disks:
            disk_type = disk.get('type', 'Unknown')
            categories[disk_type] = categories.get(disk_type, 0) + 1
        return categories
