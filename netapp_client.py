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
        """Get disk information including failed disks"""
        try:
            # Try simple disk show first
            all_disks_output = self.ssh.execute_command("storage disk show")
            
            if not all_disks_output:
                logger.warning("No disk output received")
                return {
                    'total_disks': 0,
                    'healthy_disks': 0,
                    'failed_disks': [],
                    'disks': [],
                    'disk_types': {}
                }
            
            # Log first few lines
            lines = all_disks_output.strip().split('\n')
            logger.info(f"Disk output (first 5 lines):")
            for line in lines[:5]:
                logger.info(f"  {line}")
            
            # Count disks from output
            disk_count = 0
            for line in lines:
                # Count lines that look like disk entries
                if line.strip() and not line.startswith('-') and 'disk' not in line.lower():
                    parts = line.split()
                    # Disk lines usually start with a disk identifier like "1.0.0"
                    if parts and ('.' in parts[0] or parts[0].startswith('P')):
                        disk_count += 1
            
            # Get failed disks
            failed_disks_output = self.ssh.execute_command("storage disk show -state broken,failed")
            failed_disks = []
            
            if failed_disks_output and 'No entries' not in failed_disks_output:
                failed_count = failed_disks_output.count('\n') - 5  # Rough estimate
                if failed_count > 0:
                    failed_disks = [{'name': f'disk_{i}', 'status': 'FAILED', 'reason': 'Unknown'} 
                                for i in range(failed_count)]
            
            total_disks = disk_count
            healthy_disks = total_disks - len(failed_disks)
            
            logger.info(f"Disk count: {total_disks}, Healthy: {healthy_disks}, Failed: {len(failed_disks)}")
            
            return {
                'total_disks': total_disks,
                'healthy_disks': healthy_disks,
                'failed_disks': failed_disks,
                'disks': [],
                'disk_types': {}
            }
            
        except Exception as e:
            logger.error(f"Error getting disk info: {str(e)}")
            return {
                'total_disks': 0,
                'healthy_disks': 0,
                'failed_disks': [],
                'disks': [],
                'disk_types': {}
            }

    def get_aggregate_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get aggregate information"""
        try:
            # Try multiple commands
            commands = [
                "aggr show -fields aggregate,size,available,percent-used,state",
                "storage aggregate show -fields aggregate,size,available,percent-used,state",
                "aggr show"
            ]
            
            output = None
            successful_cmd = None
            
            for cmd in commands:
                logger.info(f"Trying command: {cmd}")
                output = self.ssh.execute_command(cmd)
                if output and len(output.strip()) > 50:
                    successful_cmd = cmd
                    logger.info(f"Command successful: {cmd}")
                    break
            
            if not output:
                logger.warning("No aggregate output received from any command")
                return []
            
            # Log full output for debugging
            logger.info("="*50)
            logger.info(f"AGGREGATE OUTPUT FROM: {successful_cmd}")
            logger.info("="*50)
            for line in output.strip().split('\n')[:20]:  # First 20 lines
                logger.info(f"  | {line}")
            logger.info("="*50)
            
            aggregates = self._parse_aggregate_output(output)
            logger.info(f"Successfully parsed {len(aggregates)} aggregates")
            
            if aggregates:
                logger.info(f"Sample aggregate: {aggregates[0]}")
            
            return aggregates
            
        except Exception as e:
            logger.error(f"Error getting aggregate info: {str(e)}", exc_info=True)
            return []

    
    def get_volume_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get volume information"""
        # Try volume show command first
        volumes = self._try_volume_show_command()
        
        # If that fails or returns empty, try df command
        if not volumes:
            logger.info("Trying df command for volume info...")
            volumes = self._get_volume_info_df()
        
        return volumes
    
    def _try_volume_show_command(self) -> List[Dict[str, Any]]:
        """Try the volume show command"""
        try:
            output = self.ssh.execute_command("volume show -fields volume,size,available,percent-used,state,vserver")
            
            if not output or len(output.strip()) < 50:
                return []
            
            # Log first few lines for debugging
            lines = output.strip().split('\n')
            logger.info(f"Volume command output (first 5 lines):")
            for line in lines[:5]:
                logger.info(f"  {line}")
            
            volumes = self._parse_volume_output(output)
            logger.info(f"Parsed {len(volumes)} volumes")
            
            # Log first parsed volume for verification
            if volumes:
                logger.info(f"First parsed volume: {volumes[0]}")
            
            return volumes
            
        except Exception as e:
            logger.error(f"Error with volume show command: {str(e)}")
            return []


    def _parse_aggregate_simple(self, output: str) -> List[Dict[str, Any]]:
        """Simple aggregate parsing for 'aggr show' without -fields"""
        aggregates = []
        lines = output.strip().split('\n')
        
        logger.info(f"Trying simple aggregate parsing, {len(lines)} lines")
        
        # Look for aggregate name pattern
        current_aggr = None
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines
            if not line:
                continue
            
            # Look for aggregate section headers like "Aggregate: aggr0"
            if line.startswith('Aggregate') and ':' in line:
                aggr_name = line.split(':')[1].strip()
                current_aggr = {
                    'name': aggr_name,
                    'size': '0GB',
                    'available': '0GB',
                    'used_percent': 0,
                    'state': 'unknown'
                }
                aggregates.append(current_aggr)
                logger.debug(f"Found aggregate: {aggr_name}")
                continue
            
            # Extract size information
            if current_aggr and 'Size:' in line:
                parts = line.split(':')
                if len(parts) > 1:
                    current_aggr['size'] = parts[1].strip()
            
            # Extract available
            if current_aggr and 'Available:' in line:
                parts = line.split(':')
                if len(parts) > 1:
                    current_aggr['available'] = parts[1].strip()
            
            # Extract percentage
            if current_aggr and '%' in line and 'used' in line.lower():
                # Try to find percentage
                import re
                match = re.search(r'(\d+)%', line)
                if match:
                    current_aggr['used_percent'] = int(match.group(1))
            
            # Extract state
            if current_aggr and 'State:' in line:
                parts = line.split(':')
                if len(parts) > 1:
                    current_aggr['state'] = parts[1].strip().lower()
        
        logger.info(f"Simple parsing found {len(aggregates)} aggregates")
        return aggregates

    
    def _get_volume_info_df(self) -> List[Dict[str, Any]]:
        """Get volume information using df command (more reliable)"""
        try:
            output = self.ssh.execute_command("df -h")
            
            if not output:
                logger.warning("No df output received")
                return []
            
            volumes = []
            lines = output.strip().split('\n')
            
            # df output format:
            # Filesystem    total   used  avail capacity  Mounted on
            # /vol/vol0/    1GB     51MB  972MB    5%      /vol/vol0
            
            for i, line in enumerate(lines):
                if i == 0:  # Skip header
                    continue
                
                parts = line.split()
                if len(parts) >= 6 and '/vol/' in parts[0]:
                    try:
                        filesystem = parts[0]
                        # Extract volume name from /vol/volname/
                        vol_name = filesystem.split('/vol/')[1].rstrip('/')
                        
                        total_size = parts[1]
                        available = parts[3]
                        capacity = parts[4].replace('%', '')
                        
                        try:
                            percent_used = int(capacity)
                        except ValueError:
                            percent_used = 0
                        
                        volumes.append({
                            'name': vol_name,
                            'size': total_size,
                            'available': available,
                            'used_percent': percent_used,
                            'state': 'online',
                            'vserver': 'default'
                        })
                        
                    except Exception as e:
                        logger.warning(f"Error parsing df line: {line} - {e}")
                        continue
            
            logger.info(f"Parsed {len(volumes)} volumes from df command")
            return volumes
            
        except Exception as e:
            logger.error(f"Error getting volume info from df: {str(e)}")
            return []
    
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
            
            # Parse statistics (this is simplified - adjust based on actual output)
            if stats_output:
                metrics = self._parse_performance_metrics(stats_output)
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error getting performance metrics: {str(e)}")
            return None
    
    def _parse_disk_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse disk show output"""
        disks = []
        lines = output.strip().split('\n')
        
        # Find data start
        data_started = False
        for line in lines:
            line_lower = line.lower()
            
            # Skip headers and separators
            if not line.strip() or line.startswith('-'):
                continue
            
            # Check for header
            if 'disk' in line_lower and ('type' in line_lower or 'state' in line_lower):
                data_started = True
                continue
            
            if not data_started:
                continue
            
            # Skip summary lines
            if 'entries were displayed' in line_lower:
                break
            
            parts = line.split()
            if len(parts) >= 2:
                disks.append({
                    'name': parts[0] if len(parts) > 0 else 'Unknown',
                    'type': parts[1] if len(parts) > 1 else 'Unknown',
                    'size': parts[2] if len(parts) > 2 else 'Unknown',
                    'state': parts[3] if len(parts) > 3 else 'Unknown'
                })
        
        return disks
    
    def _parse_failed_disks(self, output: str) -> List[Dict[str, Any]]:
        """Parse failed disks output"""
        failed_disks = []
        lines = output.strip().split('\n')
        
        for line in lines:
            if 'broken' in line.lower() or 'failed' in line.lower():
                parts = line.split()
                if parts:
                    failed_disks.append({
                        'name': parts[0],
                        'status': 'FAILED',
                        'reason': ' '.join(parts[1:]) if len(parts) > 1 else 'Unknown'
                    })
        
        return failed_disks
    
    def _parse_aggregate_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse aggregate show output with better column detection"""
        aggregates = []
        lines = output.strip().split('\n')
        
        logger.info(f"Aggregate output total lines: {len(lines)}")
        
        # Check if this is tabular output or structured output
        has_columns = any('size' in line.lower() and 'available' in line.lower() for line in lines[:10])
        
        if not has_columns:
            logger.info("No column headers found, trying simple parsing")
            return self._parse_aggregate_simple(output)
        
        # Find header line
        header_line = None
        header_idx = -1
        
        for i, line in enumerate(lines):
            lower_line = line.lower()
            if 'aggregate' in lower_line and 'size' in lower_line:
                header_line = line
                header_idx = i
                logger.info(f"Found header at line {i}: {line}")
                break
        
        if not header_line:
            logger.warning("No header line found, trying simple parsing")
            return self._parse_aggregate_simple(output)
        
        # Parse header to get column indices
        header_parts = header_line.lower().split()
        logger.info(f"Header parts: {header_parts}")
        
        col_indices = {}
        for idx, col in enumerate(header_parts):
            if 'aggregate' in col or 'aggr' in col:
                col_indices['aggregate'] = idx
            elif 'size' in col:
                col_indices['size'] = idx
            elif 'available' in col or 'avail' in col:
                col_indices['available'] = idx
            elif 'percent' in col or 'used' in col:
                col_indices['percent'] = idx
            elif 'state' in col:
                col_indices['state'] = idx
        
        logger.info(f"Column indices: {col_indices}")
        
        # Must have at least aggregate, size, and available
        if 'aggregate' not in col_indices or 'size' not in col_indices:
            logger.warning("Missing required columns, trying simple parsing")
            return self._parse_aggregate_simple(output)
        
        # Find data start
        data_start_idx = header_idx + 1
        for i in range(header_idx + 1, min(header_idx + 3, len(lines))):
            if lines[i].strip().startswith('-'):
                data_start_idx = i + 1
                break
        
        logger.info(f"Data starts at line {data_start_idx}")
        
        # Parse data lines
        for i in range(data_start_idx, len(lines)):
            line = lines[i].strip()
            
            # Skip empty or summary lines
            if (not line or 
                'entries were displayed' in line.lower() or
                line.startswith('-')):
                continue
            
            parts = line.split()
            
            # Need minimum columns
            if len(parts) < max(col_indices.values()) + 1:
                logger.debug(f"Skipping line with insufficient columns: {line}")
                continue
            
            try:
                # Extract values
                aggr_name = parts[col_indices['aggregate']]
                size = parts[col_indices['size']]
                available = parts[col_indices.get('available', col_indices['size'] + 1)]
                
                # Get percentage
                if 'percent' in col_indices and len(parts) > col_indices['percent']:
                    percent_str = parts[col_indices['percent']].replace('%', '').replace('-', '0')
                else:
                    # Try to calculate
                    percent_str = '0'
                
                try:
                    percent_used = int(float(percent_str))
                except ValueError:
                    # Calculate from size and available
                    percent_used = self._calculate_percent_used(size, available)
                
                # Get state
                if 'state' in col_indices and len(parts) > col_indices['state']:
                    state = parts[col_indices['state']].lower()
                else:
                    state = 'online'
                
                aggregates.append({
                    'name': aggr_name,
                    'size': size,
                    'available': available,
                    'used_percent': percent_used,
                    'state': state
                })
                
                logger.info(f"✓ Parsed aggregate: {aggr_name} | {size} | {available} | {percent_used}% | {state}")
                
            except (ValueError, IndexError, KeyError) as e:
                logger.warning(f"Error parsing aggregate line: {line[:100]} - {e}")
                continue
        
        logger.info(f"Successfully parsed {len(aggregates)} aggregates")
        return aggregates


    
    def _parse_volume_output(self, output: str) -> List[Dict[str, Any]]:
        """Parse volume show output with better column detection"""
        volumes = []
        lines = output.strip().split('\n')
        
        logger.info(f"Volume output total lines: {len(lines)}")
        
        # Find header line to determine column positions
        header_line = None
        header_idx = -1
        column_positions = {}
        
        for i, line in enumerate(lines):
            lower_line = line.lower()
            if 'volume' in lower_line and 'size' in lower_line:
                header_line = line
                header_idx = i
                logger.info(f"Found header at line {i}: {line}")
                break
        
        if not header_line:
            logger.warning("No header line found in volume output")
            return []
        
        # Parse header to get column names and positions
        # Common formats:
        # "vserver    volume      size    available percent-used state"
        # "volume     size        available percent-used state    vserver"
        
        header_parts = header_line.lower().split()
        logger.info(f"Header parts: {header_parts}")
        
        # Determine column order
        col_indices = {}
        for idx, col in enumerate(header_parts):
            if 'vserver' in col:
                col_indices['vserver'] = idx
            elif 'volume' in col:
                col_indices['volume'] = idx
            elif 'size' in col:
                col_indices['size'] = idx
            elif 'available' in col or 'avail' in col:
                col_indices['available'] = idx
            elif 'percent' in col or 'used' in col:
                col_indices['percent'] = idx
            elif 'state' in col:
                col_indices['state'] = idx
        
        logger.info(f"Column indices: {col_indices}")
        
        # Find separator line (dashes)
        data_start_idx = header_idx + 1
        for i in range(header_idx + 1, min(header_idx + 3, len(lines))):
            if lines[i].strip().startswith('-'):
                data_start_idx = i + 1
                break
        
        logger.info(f"Data starts at line {data_start_idx}")
        
        # Parse data lines
        for i in range(data_start_idx, len(lines)):
            line = lines[i].strip()
            
            # Skip empty or summary lines
            if (not line or 
                'entries were displayed' in line.lower() or
                line.startswith('-')):
                continue
            
            parts = line.split()
            
            # Need minimum columns
            if len(parts) < 4:
                continue
            
            try:
                # Extract values based on column indices
                volume_name = parts[col_indices.get('volume', 0)] if 'volume' in col_indices else parts[0]
                vserver = parts[col_indices.get('vserver', 0)] if 'vserver' in col_indices else 'Unknown'
                size = parts[col_indices.get('size', 1)]
                available = parts[col_indices.get('available', 2)]
                state = parts[col_indices.get('state', 4)] if 'state' in col_indices and len(parts) > col_indices['state'] else 'online'
                
                # Get percentage
                if 'percent' in col_indices and len(parts) > col_indices['percent']:
                    percent_str = parts[col_indices['percent']].replace('%', '').replace('-', '0')
                else:
                    percent_str = parts[3].replace('%', '').replace('-', '0')
                
                try:
                    percent_used = int(float(percent_str))
                except ValueError:
                    # Calculate from size and available
                    percent_used = self._calculate_percent_used(size, available)
                
                volumes.append({
                    'name': volume_name,
                    'size': size,
                    'available': available,
                    'used_percent': percent_used,
                    'state': state.lower(),
                    'vserver': vserver
                })
                
                logger.debug(f"Parsed: {volume_name} - {size} - {percent_used}%")
                
            except (ValueError, IndexError) as e:
                logger.warning(f"Error parsing line: {line[:100]} - {e}")
                continue
        
        logger.info(f"Successfully parsed {len(volumes)} volumes")
        return volumes

    
    def _calculate_percent_used(self, size_str: str, available_str: str) -> int:
        """Calculate percentage used from size and available strings"""
        try:
            # Convert size strings like "15.32TB" to bytes
            def to_bytes(s):
                s = s.upper().strip()
                multipliers = {
                    'KB': 1024,
                    'MB': 1024**2,
                    'GB': 1024**3,
                    'TB': 1024**4,
                    'PB': 1024**5
                }
                
                for unit, mult in multipliers.items():
                    if unit in s:
                        num = float(s.replace(unit, '').strip())
                        return num * mult
                
                # Try as plain number (bytes)
                try:
                    return float(s)
                except:
                    return 0
            
            total_bytes = to_bytes(size_str)
            avail_bytes = to_bytes(available_str)
            
            if total_bytes > 0:
                used_bytes = total_bytes - avail_bytes
                percent = int((used_bytes / total_bytes) * 100)
                return max(0, min(100, percent))  # Clamp between 0-100
            
        except Exception as e:
            logger.debug(f"Could not calculate percentage for {size_str}/{available_str}: {e}")
        
        return 0
    
    def _categorize_disks(self, disks: List[Dict[str, Any]]) -> Dict[str, int]:
        """Categorize disks by type"""
        categories = {}
        for disk in disks:
            disk_type = disk.get('type', 'Unknown')
            categories[disk_type] = categories.get(disk_type, 0) + 1
        return categories
    
    def _parse_performance_metrics(self, output: str) -> Dict[str, Any]:
        """Parse performance metrics output"""
        # This is a simplified parser - adjust based on actual NetApp output format
        metrics = {
            'cpu_usage': 0,
            'iops': 0,
            'latency': 0,
            'throughput': 0
        }
        
        # Add actual parsing logic based on your NetApp version output
        # Example:
        # lines = output.strip().split('\n')
        # for line in lines:
        #     if 'cpu_busy' in line.lower():
        #         # Parse CPU usage
        #         pass
        #     elif 'total_ops' in line.lower():
        #         # Parse IOPS
        #         pass
        
        return metrics
