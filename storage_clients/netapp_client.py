import re
import logging
from typing import Dict, List, Any, Optional
from utils.ssh_handler import SSHHandler

logger = logging.getLogger(__name__)

class NetAppClient:
    """Client to interact with NetApp storage via SSH"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.ssh = SSHHandler(
            hostname=config['hostname'],
            username=config['username'],
            password=config.get('password'),
            ssh_key_path=config.get('ssh_key_path'),
            port=config.get('port', 22),
            timeout=config.get('timeout', 30)
        )
        self.connected = False
    
    def connect(self) -> bool:
        """Connect to NetApp storage"""
        self.connected = self.ssh.connect()
        return self.connected
    
    def disconnect(self):
        """Disconnect from storage"""
        self.ssh.disconnect()
        self.connected = False
    
    def get_system_info(self) -> Optional[Dict[str, Any]]:
        """Get basic system information"""
        try:
            output = self.ssh.execute_command("version")
            if not output:
                return None
            
            system_info = {
                'version': output.strip(),
                'hostname': self.config['name'],
                'status': 'online'
            }
            
            # Get cluster status
            cluster_output = self.ssh.execute_command("cluster show")
            if cluster_output:
                system_info['cluster_info'] = cluster_output.strip()
            
            return system_info
            
        except Exception as e:
            logger.error(f"Error getting system info: {str(e)}")
            return None
    
    def get_disk_info(self) -> Optional[Dict[str, Any]]:
        """Get detailed disk information"""
        try:
            logger.info("Fetching disk information...")
            
            # Use simple disk show command
            disk_output = self.ssh.execute_command('disk show')
            
            if not disk_output:
                logger.error("Failed to get disk information")
                return self._empty_disk_info()
            
            logger.info(f"Disk output received: {len(disk_output)} characters")
            
            # DEBUG: Print first 1000 characters to see format
            logger.info("=== DISK OUTPUT START ===")
            logger.info(disk_output[:1000])
            logger.info("=== DISK OUTPUT END ===")
            
            disks = self._parse_disk_show_output(disk_output)
            
            if not disks or len(disks) == 0:
                logger.warning("No disks parsed from 'disk show', trying 'storage disk show'")
                disk_output = self.ssh.execute_command('storage disk show')
                if disk_output:
                    disks = self._parse_disk_show_output(disk_output)
            
            logger.info(f"Total disks parsed: {len(disks)}")
            
            # Count failed/spare disks
            failed_disks = [d for d in disks if d.get('container_type', '').lower() in ['failed', 'broken']]
            spare_disks = [d for d in disks if d.get('container_type', '').lower() == 'spare']
            
            # Count by type
            disk_types = {}
            for disk in disks:
                dtype = disk.get('type', 'UNKNOWN')
                disk_types[dtype] = disk_types.get(dtype, 0) + 1
            
            # Count by aggregate
            disk_by_aggregate = {}
            for disk in disks:
                agg = disk.get('aggregate', 'Unassigned')
                if agg and agg != '-' and agg != 'N/A':
                    disk_by_aggregate[agg] = disk_by_aggregate.get(agg, 0) + 1
            
            return {
                'total_disks': len(disks),
                'healthy_disks': len(disks) - len(failed_disks),
                'failed_disks': failed_disks,
                'spare_disks': spare_disks,
                'disks': disks,
                'disk_types': disk_types,
                'disk_by_aggregate': disk_by_aggregate
            }
            
        except Exception as e:
            logger.error(f"Error getting disk info: {str(e)}", exc_info=True)
            return self._empty_disk_info()
    
    def _empty_disk_info(self):
        """Return empty disk info structure"""
        return {
            'total_disks': 0,
            'healthy_disks': 0,
            'failed_disks': [],
            'spare_disks': [],
            'disks': [],
            'disk_types': {},
            'disk_by_aggregate': {}
        }
    
    def _parse_disk_show_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse standard 'disk show' output"""
        disks = []
        lines = output.strip().split('\n')
        
        logger.info(f"Parsing disk output: {len(lines)} lines")
        
        # Find where actual data starts
        data_started = False
        
        for line in lines:
            line_original = line
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # Skip info messages
            if line.startswith('Info:') or line.startswith('Last login'):
                continue
            
            # Skip header lines
            if 'Disk' in line and 'Size' in line and 'Type' in line:
                continue
            
            # Skip separator lines
            if line.startswith('---'):
                data_started = True
                continue
            
            if not data_started:
                continue
            
            # Stop at summary or info lines
            if 'entries were displayed' in line.lower() or 'Info:' in line:
                break
            
            # Look for disk name pattern: starts with number.number.number
            # Example: "1.0.0                6.99TB     0   0 SSD     shared      N1_Aggr1, N2_Aggr1, OS_aggr_node1 node1"
            if not re.match(r'^\d+\.\d+\.\d+', line):
                continue
            
            # Parse the disk line - use original line for better spacing
            parts = line.split()
            
            if len(parts) < 5:
                logger.debug(f"Skipping line with < 5 parts: {line[:80]}")
                continue
            
            try:
                disk_name = parts[0]
                size = parts[1]
                shelf = parts[2] if len(parts) > 2 and parts[2].isdigit() else '-'
                bay = parts[3] if len(parts) > 3 and parts[3].isdigit() else '-'
                dtype = parts[4] if len(parts) > 4 else 'DISK'
                
                # Handle container type - can be "aggregate", "spare", "shared", "broken"
                container_type = parts[5] if len(parts) > 5 else 'unknown'
                
                # For shared disks, aggregates are in parts 6+
                # For regular disks, aggregate is part 6, owner is part 7
                if container_type == 'shared':
                    # Multiple aggregates - take first one
                    aggregate = parts[6].rstrip(',') if len(parts) > 6 else 'shared'
                    owner = parts[-1] if len(parts) > 7 else 'N/A'
                else:
                    aggregate = parts[6] if len(parts) > 6 else 'N/A'
                    owner = parts[7] if len(parts) > 7 else 'N/A'
                
                # Determine state
                if container_type.lower() == 'spare':
                    state = 'spare'
                elif container_type.lower() in ['broken', 'failed']:
                    state = 'failed'
                elif container_type.lower() == 'shared':
                    state = 'shared'
                else:
                    state = 'online'
                
                disk = {
                    'name': disk_name,
                    'size': size,
                    'shelf': shelf,
                    'bay': bay,
                    'type': dtype,
                    'container_type': container_type,
                    'aggregate': aggregate,
                    'owner': owner,
                    'state': state,
                    'model': dtype,
                    'serial': '',
                    'firmware': ''
                }
                
                disks.append(disk)
                logger.debug(f"✓ Parsed disk: {disk_name} | {dtype} | {size} | {container_type} | {aggregate}")
                
            except Exception as e:
                logger.warning(f"Error parsing disk line: {line[:80]} - {e}")
                continue
        
        logger.info(f"Successfully parsed {len(disks)} disks")
        return disks

    
    def get_aggregate_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get aggregate information"""
        try:
            logger.info("Fetching aggregate information...")
            
            agg_output = self.ssh.execute_command('aggr show')
            
            if not agg_output:
                logger.error("Failed to get aggregate information")
                return []
            
            logger.info(f"Aggregate output received: {len(agg_output)} characters")
            
            aggregates = self._parse_aggr_show_output(agg_output)
            
            logger.info(f"Parsed {len(aggregates)} aggregates")
            return aggregates
            
        except Exception as e:
            logger.error(f"Error getting aggregate info: {str(e)}")
            return []
    
    def _parse_aggr_show_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse standard 'aggr show' output"""
        aggregates = []
        lines = output.strip().split('\n')
        
        logger.info(f"Parsing aggregate output: {len(lines)} lines")
        
        data_started = False
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # Skip header
            if 'Aggregate' in line and 'Size' in line:
                continue
            
            # Skip separator
            if line.startswith('---'):
                data_started = True
                continue
            
            if not data_started:
                continue
            
            # Stop at summary
            if 'entries were displayed' in line.lower():
                break
            
            # Parse aggregate line
            parts = line.split()
            
            if len(parts) < 4:
                continue
            
            try:
                name = parts[0]
                size = parts[1]
                available = parts[2]
                used_pct = parts[3].rstrip('%')
                state = parts[4] if len(parts) > 4 else 'online'
                nodes = parts[6] if len(parts) > 6 else 'N/A'
                
                # Get RAID status (usually last item, might have comma)
                raid_status = 'normal'
                if len(parts) > 7:
                    # Join remaining parts for RAID status
                    raid_parts = parts[7:]
                    raid_status = ' '.join(raid_parts).rstrip(',')
                
                try:
                    used_percent = int(used_pct)
                except:
                    used_percent = 0
                
                aggregates.append({
                    'name': name,
                    'size': size,
                    'available': available,
                    'used_percent': used_percent,
                    'state': state.lower(),
                    'raid_status': raid_status,
                    'nodes': nodes
                })
                
                logger.debug(f"✓ Parsed aggregate: {name} | {size} | {used_percent}% | {state}")
                
            except Exception as e:
                logger.warning(f"Error parsing aggregate line: {line[:80]} - {e}")
                continue
        
        logger.info(f"Successfully parsed {len(aggregates)} aggregates")
        return aggregates
    
    def get_volume_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get volume information"""
        try:
            logger.info("Fetching volume information...")
            
            vol_output = self.ssh.execute_command('vol show')
            
            if not vol_output:
                logger.error("Failed to get volume information")
                return []
            
            logger.info(f"Volume output received: {len(vol_output)} characters")
            
            volumes = self._parse_vol_show_output(vol_output)
            
            logger.info(f"Parsed {len(volumes)} volumes")
            return volumes
            
        except Exception as e:
            logger.error(f"Error getting volume info: {str(e)}")
            return []
    
    def _parse_vol_show_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse standard 'vol show' output"""
        volumes = []
        lines = output.strip().split('\n')
        
        logger.info(f"Parsing volume output: {len(lines)} lines")
        
        data_started = False
        current_vserver = None
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # Skip header
            if 'Vserver' in line and 'Volume' in line:
                continue
            
            # Skip separator
            if line.startswith('---'):
                data_started = True
                continue
            
            if not data_started:
                continue
            
            # Stop at summary
            if 'entries were displayed' in line.lower():
                break
            
            parts = line.split()
            
            if not parts:
                continue
            
            try:
                # NetApp output can wrap - vserver on one line, volume details on next
                # Check if line has full volume info (8+ parts) or just vserver name
                
                if len(parts) >= 7:
                    # Full line with all info
                    vserver = parts[0]
                    volume = parts[1]
                    aggregate = parts[2]
                    state = parts[3]
                    vol_type = parts[4]
                    size = parts[5]
                    available = parts[6]
                    used_pct = parts[7].rstrip('%') if len(parts) > 7 else '0'
                    
                    current_vserver = vserver
                    
                elif len(parts) == 1:
                    # Just vserver name - volume info will be on next line
                    current_vserver = parts[0]
                    continue
                    
                elif len(parts) >= 6 and current_vserver:
                    # Continuation line with volume info
                    volume = parts[0]
                    aggregate = parts[1]
                    state = parts[2]
                    vol_type = parts[3]
                    size = parts[4]
                    available = parts[5]
                    used_pct = parts[6].rstrip('%') if len(parts) > 6 else '0'
                    vserver = current_vserver
                    
                else:
                    continue
                
                # Parse percentage
                try:
                    used_percent = int(used_pct)
                except:
                    used_percent = 0
                
                volumes.append({
                    'name': volume,
                    'vserver': vserver,
                    'aggregate': aggregate,
                    'size': size,
                    'available': available,
                    'used_percent': used_percent,
                    'state': state.lower(),
                    'type': vol_type
                })
                
                logger.debug(f"✓ Parsed volume: {volume} | {vserver} | {aggregate} | {used_percent}%")
                
            except Exception as e:
                logger.warning(f"Error parsing volume line: {line[:80]} - {e}")
                continue
        
        logger.info(f"Successfully parsed {len(volumes)} volumes")
        return volumes
    
    def get_performance_metrics(self) -> Optional[Dict[str, Any]]:
        """Get performance metrics"""
        try:
            # Get system statistics
            stats_output = self.ssh.execute_command("statistics show -object system:node -counter cpu_busy,total_ops")
            
            metrics = {
                'cpu_usage': 0,
                'iops': 0,
                'latency': 0,
                'throughput': 0
            }
            
            if stats_output:
                metrics = self._parse_performance_metrics(stats_output)
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error getting performance metrics: {str(e)}")
            return None
    
    def _parse_performance_metrics(self, output: str) -> Dict[str, Any]:
        """Parse performance metrics output"""
        metrics = {
            'cpu_usage': 0,
            'iops': 0,
            'latency': 0,
            'throughput': 0
        }
        
        # Add actual parsing logic based on your NetApp version output
        return metrics
