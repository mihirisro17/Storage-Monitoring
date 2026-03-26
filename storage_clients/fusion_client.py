import re
import logging
from typing import Dict, List, Any, Optional
from storage_clients.base_client import BaseStorageClient

logger = logging.getLogger(__name__)


class FusionClient(BaseStorageClient):
    """Client for Fusion Store Storage Server"""
    
    def get_system_info(self) -> Optional[Dict[str, Any]]:
        """Get Fusion Store system information"""
        try:
            # Fusion Store typically uses Linux commands
            output = self.ssh.execute_command("cat /etc/os-release; uname -a")
            if not output:
                return None
            
            # Get hostname
            hostname_output = self.ssh.execute_command("hostname")
            
            return {
                'version': output.strip()[:200],  # First 200 chars
                'hostname': hostname_output.strip() if hostname_output else self.config['name'],
                'status': 'online',
                'storage_type': 'Fusion Store'
            }
            
        except Exception as e:
            logger.error(f"Error getting Fusion Store system info: {str(e)}")
            return None
    
    def get_disk_info(self) -> Optional[Dict[str, Any]]:
        """Get disk information from Fusion Store"""
        try:
            # Use standard Linux commands
            output = self.ssh.execute_command("lsblk -d -o NAME,SIZE,TYPE,MODEL,STATE | grep disk")
            
            if not output:
                logger.warning("No disk output received")
                return {
                    'total_disks': 0,
                    'healthy_disks': 0,
                    'failed_disks': [],
                    'disks': [],
                    'disk_types': {}
                }
            
            disks = []
            failed_disks = []
            
            lines = output.strip().split('\n')
            for line in lines:
                parts = line.split()
                if len(parts) >= 3:
                    name = parts[0]
                    size = parts[1]
                    state = parts[-1] if len(parts) > 4 else 'running'
                    
                    disk_info = {
                        'name': name,
                        'size': size,
                        'type': 'disk',
                        'state': state
                    }
                    
                    disks.append(disk_info)
                    
                    if state.lower() not in ['running', 'active', 'live']:
                        failed_disks.append({
                            'name': name,
                            'status': 'FAILED',
                            'reason': f'State: {state}'
                        })
            
            return {
                'total_disks': len(disks),
                'healthy_disks': len(disks) - len(failed_disks),
                'failed_disks': failed_disks,
                'disks': disks,
                'disk_types': {'DISK': len(disks)}
            }
            
        except Exception as e:
            logger.error(f"Error getting Fusion Store disk info: {str(e)}")
            return None
    
    def get_aggregate_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get pool/RAID information from Fusion Store"""
        try:
            aggregates = []
            
            # Check for ZFS pools
            logger.info("Checking for ZFS pools...")
            zfs_output = self.ssh.execute_command("which zpool >/dev/null 2>&1 && zpool list -H")
            
            if zfs_output and len(zfs_output.strip()) > 0 and 'command not found' not in zfs_output:
                logger.info("Found ZFS pools")
                return self._parse_zfs_pools(zfs_output)
            
            # Check for LVM volume groups
            logger.info("Checking for LVM volume groups...")
            lvm_output = self.ssh.execute_command("which vgs >/dev/null 2>&1 && vgs --noheadings --units g")
            
            if lvm_output and len(lvm_output.strip()) > 0 and 'command not found' not in lvm_output:
                logger.info("Found LVM volume groups")
                return self._parse_lvm_vgs(lvm_output)
            
            # Check for mdadm RAID
            logger.info("Checking for mdadm RAID...")
            mdadm_output = self.ssh.execute_command("cat /proc/mdstat 2>/dev/null")
            
            if mdadm_output and 'md' in mdadm_output:
                logger.info("Found mdadm RAID arrays")
                return self._parse_mdadm(mdadm_output)
            
            # Fallback: Use df to create pseudo-aggregates based on major filesystems
            logger.info("No RAID/pool management found, using df as fallback...")
            df_output = self.ssh.execute_command("df -h / /home /data /mnt/* 2>/dev/null | grep -v tmpfs")
            
            if df_output:
                return self._create_pseudo_aggregates_from_df(df_output)
            
            logger.warning("No storage pool/aggregate information available")
            return []
            
        except Exception as e:
            logger.error(f"Error getting Fusion Store aggregate info: {str(e)}")
            return []

    def _create_pseudo_aggregates_from_df(self, output: str) -> List[Dict[str, Any]]:
        """Create pseudo-aggregates from major filesystems"""
        aggregates = []
        lines = output.strip().split('\n')
        
        for i, line in enumerate(lines):
            if i == 0:  # Skip header
                continue
            
            parts = line.split()
            if len(parts) >= 6:
                filesystem = parts[0]
                size = parts[1]
                available = parts[3]
                percent = parts[4].replace('%', '')
                mountpoint = parts[5]
                
                # Only include major mount points
                if mountpoint in ['/', '/home', '/data'] or mountpoint.startswith('/mnt'):
                    try:
                        percent_used = int(percent)
                    except:
                        percent_used = 0
                    
                    aggregates.append({
                        'name': f"filesystem_{mountpoint.replace('/', '_').strip('_') or 'root'}",
                        'size': size,
                        'available': available,
                        'used_percent': percent_used,
                        'state': 'online'
                    })
        
        return aggregates

    
    def get_volume_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get volume information from Fusion Store"""
        try:
            # Use df command for mounted filesystems
            output = self.ssh.execute_command("df -h -x tmpfs -x devtmpfs -x squashfs")
            
            if not output:
                return []
            
            volumes = []
            lines = output.strip().split('\n')
            
            for i, line in enumerate(lines):
                if i == 0:  # Skip header
                    continue
                
                parts = line.split()
                if len(parts) >= 6:
                    filesystem = parts[0]
                    size = parts[1]
                    used = parts[2]
                    available = parts[3]
                    percent = parts[4].replace('%', '')
                    mountpoint = parts[5]
                    
                    try:
                        percent_used = int(percent)
                    except:
                        percent_used = 0
                    
                    volumes.append({
                        'name': mountpoint.replace('/', '_').strip('_') or 'root',
                        'size': size,
                        'available': available,
                        'used_percent': percent_used,
                        'state': 'online',
                        'vserver': filesystem
                    })
            
            logger.info(f"Parsed {len(volumes)} Fusion Store volumes")
            return volumes
            
        except Exception as e:
            logger.error(f"Error getting Fusion Store volume info: {str(e)}")
            return []
    
    def _parse_zfs_pools(self, output: str) -> List[Dict[str, Any]]:
        """Parse ZFS pool information"""
        pools = []
        lines = output.strip().split('\n')
        
        for line in lines:
            parts = line.split()
            if len(parts) >= 4:
                name = parts[0]
                size = parts[1]
                alloc = parts[2]
                free = parts[3]
                
                # Calculate percentage
                try:
                    size_bytes = self._parse_size_to_bytes(size)
                    free_bytes = self._parse_size_to_bytes(free)
                    percent = int(((size_bytes - free_bytes) / size_bytes) * 100)
                except:
                    percent = 0
                
                pools.append({
                    'name': name,
                    'size': size,
                    'available': free,
                    'used_percent': percent,
                    'state': 'online'
                })
        
        return pools
    
    def _parse_lvm_vgs(self, output: str) -> List[Dict[str, Any]]:
        """Parse LVM volume groups"""
        vgs = []
        lines = output.strip().split('\n')
        
        for line in lines:
            parts = line.split()
            if len(parts) >= 6:
                name = parts[0]
                size = parts[5]
                free = parts[6]
                
                percent = self._calculate_percent_used(size, free)
                
                vgs.append({
                    'name': name,
                    'size': size,
                    'available': free,
                    'used_percent': percent,
                    'state': 'online'
                })
        
        return vgs
    
    def _parse_mdadm(self, output: str) -> List[Dict[str, Any]]:
        """Parse mdadm RAID arrays"""
        arrays = []
        
        # Simple parsing for mdadm
        lines = output.strip().split('\n')
        current_array = None
        
        for line in lines:
            if line.startswith('md'):
                parts = line.split()
                if parts:
                    current_array = {
                        'name': parts[0],
                        'size': 'Unknown',
                        'available': 'Unknown',
                        'used_percent': 0,
                        'state': 'active' if 'active' in line else 'unknown'
                    }
                    arrays.append(current_array)
        
        return arrays
    
    def _parse_size_to_bytes(self, size_str: str) -> float:
        """Convert size string to bytes"""
        size_str = size_str.upper()
        multipliers = {
            'K': 1024,
            'M': 1024**2,
            'G': 1024**3,
            'T': 1024**4,
            'P': 1024**5
        }
        
        for unit, mult in multipliers.items():
            if unit in size_str:
                num = float(re.sub(r'[^0-9.]', '', size_str))
                return num * mult
        
        return float(re.sub(r'[^0-9.]', '', size_str))
