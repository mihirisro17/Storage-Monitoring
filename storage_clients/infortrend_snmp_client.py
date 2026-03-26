import logging
from typing import Dict, List, Any, Optional
from storage_clients.base_client import BaseStorageClient
from utils.snmp_handler import SNMPHandler

logger = logging.getLogger(__name__)


class InfortrendSNMPClient(BaseStorageClient):
    """Client for Infortrend Storage using SNMP"""
    
    # Standard SNMP OIDs
    OID_SYS_DESC = '1.3.6.1.2.1.1.1.0'
    OID_SYS_NAME = '1.3.6.1.2.1.1.5.0'
    OID_SYS_UPTIME = '1.3.6.1.2.1.1.3.0'
    
    # Infortrend specific OIDs
    OID_PHYSICAL_DISK = '1.3.6.1.4.1.1714.1.1.6'   # Physical disk details
    OID_RAID_TABLE = '1.3.6.1.4.1.1714.1.1.8'      # RAID sets
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.storage_type = config.get('type', 'infortrend')
        self.connected = False
        
        community = config.get('snmp_community', 'public')
        port = config.get('snmp_port', 161)
        
        self.snmp = SNMPHandler(
            hostname=config['hostname'],
            community=community,
            port=port,
            timeout=config.get('timeout', 5)
        )
    
    def connect(self) -> bool:
        """Test SNMP connection"""
        try:
            logger.info(f"Testing SNMP connection to {self.config['hostname']}")
            sys_desc = self.snmp.get(self.OID_SYS_DESC)
            
            if sys_desc:
                logger.info(f"Connected to Infortrend via SNMP: {sys_desc}")
                self.connected = True
                return True
            
        except Exception as e:
            logger.error(f"Failed to connect via SNMP: {str(e)}")
        
        return False
    
    def disconnect(self):
        """Disconnect (SNMP is stateless)"""
        self.connected = False
    
    def get_system_info(self) -> Optional[Dict[str, Any]]:
        """Get system information via SNMP"""
        try:
            sys_desc = self.snmp.get(self.OID_SYS_DESC) or 'Unknown'
            sys_name = self.snmp.get(self.OID_SYS_NAME) or self.config['name']
            sys_uptime = self.snmp.get(self.OID_SYS_UPTIME) or 'Unknown'
            
            return {
                'version': f"{sys_desc} (Uptime: {sys_uptime})",
                'hostname': sys_name,
                'status': 'online',
                'storage_type': 'Infortrend (SNMP)',
                'uptime': sys_uptime,
                'monitoring_method': 'SNMP'
            }
            
        except Exception as e:
            logger.error(f"Error getting system info: {str(e)}")
            return None
    
    def get_disk_info(self) -> Optional[Dict[str, Any]]:
        """Get disk information via SNMP"""
        try:
            logger.info("Fetching physical disk information...")
            disk_results = self.snmp.walk(self.OID_PHYSICAL_DISK, max_time=30)
            
            logger.info(f"Found {len(disk_results)} physical disk SNMP entries")
            
            disks = self._parse_physical_disks(disk_results)
            
            # Failed disks: state is not 'online' or 'spare'
            failed_disks = [d for d in disks if d.get('state') not in ['online', 'spare']]
            
            # Count by model/type
            disk_types = {}
            for disk in disks:
                model = disk.get('model', 'Unknown').split()[0]  # First word of model
                disk_types[model] = disk_types.get(model, 0) + 1
            
            return {
                'total_disks': len(disks),
                'healthy_disks': len(disks) - len(failed_disks),
                'failed_disks': failed_disks,
                'disks': disks,
                'disk_types': disk_types
            }
            
        except Exception as e:
            logger.error(f"Error getting disk info: {str(e)}")
            return {'total_disks': 0, 'healthy_disks': 0, 'failed_disks': [], 'disks': [], 'disk_types': {}}
    
    def get_aggregate_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get RAID set information via SNMP"""
        try:
            logger.info("Fetching RAID set information...")
            raid_results = self.snmp.walk(self.OID_RAID_TABLE, max_time=20)
            
            logger.info(f"Found {len(raid_results)} RAID SNMP entries")
            
            aggregates = self._parse_raid_sets(raid_results)
            
            logger.info(f"Parsed {len(aggregates)} RAID sets")
            return aggregates
            
        except Exception as e:
            logger.error(f"Error getting RAID info: {str(e)}")
            return []
    
    def get_volume_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get volume information - use RAID sets as volumes"""
        try:
            # Use RAID sets as volumes
            logger.info("Using RAID sets as volumes for Infortrend")
            
            raid_results = self.snmp.walk(self.OID_RAID_TABLE, max_time=20)
            raid_dict = {}
            
            for oid, value in raid_results:
                parts = oid.replace('iso.', '').split('.')
                if len(parts) >= 3:
                    column = parts[-2]
                    index = parts[-1]
                    
                    if index not in raid_dict:
                        raid_dict[index] = {}
                    raid_dict[index][column] = value
            
            volumes = []
            for index, data in raid_dict.items():
                raid_id = data.get('2', index)
                status = data.get('3', '0')
                raid_level = data.get('4', '0')
                capacity = data.get('9', '0')
                
                # RAID level mapping
                level_map = {'5': 'RAID-5', '2': 'RAID-1+0', '1': 'RAID-1', '0': 'RAID-0', '3': 'RAID-3', '4': 'RAID-4'}
                level_str = level_map.get(raid_level, f'RAID-{raid_level}')
                
                # Status: 1 = online
                state = 'online' if status == '1' else 'degraded' if status == '2' else 'offline'
                
                # Only include online/degraded RAID sets
                if state != 'offline':
                    # Estimate size
                    try:
                        cap_int = int(capacity)
                        size_str = f"{cap_int}GB" if cap_int < 1024 else f"{cap_int/1024:.2f}TB"
                    except:
                        size_str = 'Unknown'
                    
                    volumes.append({
                        'name': f"RAID-{raid_id} ({level_str})",
                        'size': size_str,
                        'available': 'N/A',
                        'used_percent': 0,  # SNMP doesn't provide usage info
                        'state': state,
                        'vserver': 'default'
                    })
            
            logger.info(f"Created {len(volumes)} volumes from RAID sets")
            return volumes
            
        except Exception as e:
            logger.error(f"Error getting volume info: {str(e)}")
            return []
    
    def _parse_physical_disks(self, snmp_data: List[tuple]) -> List[Dict[str, Any]]:
        """Parse physical disk SNMP data"""
        disk_dict = {}
        
        for oid, value in snmp_data:
            parts = oid.replace('iso.', '').split('.')
            if len(parts) >= 3:
                column = parts[-2]
                index = parts[-1]
                
                if index not in disk_dict:
                    disk_dict[index] = {}
                disk_dict[index][column] = value
        
        disks = []
        for index, data in disk_dict.items():
            # From exploration: col_2=2 means online, col_3=8 means HDD type
            status = data.get('2', '0')  # col_2 = status
            disk_type_code = data.get('3', '0')  # col_3 = disk type code
            slot = data.get('4', index)  # col_4 = slot number
            capacity_sectors = data.get('7', '0')  # col_7 = total sectors
            model = data.get('15', '').strip()  # col_15 = model
            firmware = data.get('16', '').strip()  # col_16 = firmware
            serial = data.get('17', '').strip()  # col_17 = serial number
            
            # Skip if no model (empty slot)
            if not model or len(model) < 3:
                continue
            
            # Calculate size from sectors
            try:
                sectors = int(capacity_sectors)
                size_gb = (sectors * 512) / (1024**3)
                size_str = f"{size_gb:.0f}GB" if size_gb < 1024 else f"{size_gb/1024:.1f}TB"
            except:
                size_str = 'Unknown'
            
            # CORRECT STATUS MAPPING based on exploration data
            # All working disks showed status=2, type=8
            if status == '2':  # Online/in use
                state = 'online'
            elif status == '4':  # Spare/available
                state = 'spare'
            elif status == '0':  # Offline/missing
                state = 'offline'
            elif status == '1':  # Failed
                state = 'failed'
            else:
                # Default: if has model and sectors, assume online
                state = 'online' if int(capacity_sectors) > 0 else 'offline'
            
            # Determine disk type from model name
            model_upper = model.upper()
            if 'NVME' in model_upper or 'KCM' in model_upper:
                dtype = 'NVMe'
            elif 'SAS' in model_upper:
                dtype = 'SAS'
            elif 'SATA' in model_upper:
                dtype = 'SATA'
            elif 'ST' in model_upper:  # Seagate usually SAS
                dtype = 'SAS'
            else:
                dtype = 'HDD'
            
            disks.append({
                'name': f"Slot-{slot}",
                'size': size_str,
                'model': model,
                'type': dtype,
                'state': state,
                'serial': serial,
                'firmware': firmware
            })
        
        logger.info(f"Parsed {len(disks)} physical disks")
        return disks
    
    def _parse_raid_sets(self, snmp_data: List[tuple]) -> List[Dict[str, Any]]:
        """Parse RAID set SNMP data"""
        raid_dict = {}
        
        for oid, value in snmp_data:
            parts = oid.replace('iso.', '').split('.')
            if len(parts) >= 3:
                column = parts[-2]
                index = parts[-1]
                
                if index not in raid_dict:
                    raid_dict[index] = {}
                raid_dict[index][column] = value
        
        raids = []
        for index, data in raid_dict.items():
            raid_id = data.get('2', index)  # col_2 = RAID ID
            status = data.get('3', '0')  # col_3 = status (1 = online)
            raid_level = data.get('4', '0')  # col_4 = RAID level
            capacity = data.get('9', '0')  # col_9 = capacity
            
            # RAID level mapping
            level_map = {
                '0': 'RAID-0',
                '1': 'RAID-1', 
                '2': 'RAID-1+0',
                '3': 'RAID-3',
                '4': 'RAID-4',
                '5': 'RAID-5',
                '6': 'RAID-6'
            }
            level_str = level_map.get(raid_level, f'RAID-{raid_level}')
            
            # Status: 1 = online
            state = 'online' if status == '1' else 'degraded' if status == '2' else 'offline'
            
            # Estimate size
            try:
                cap_int = int(capacity)
                size_str = f"{cap_int}GB" if cap_int < 1024 else f"{cap_int/1024:.2f}TB"
            except:
                size_str = 'Unknown'
            
            raids.append({
                'name': f"RAID-{raid_id} ({level_str})",
                'size': size_str,
                'available': 'N/A',
                'used_percent': 0,  # Not available in SNMP
                'state': state
            })
        
        return raids
