from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from utils.ssh_handler import SSHHandler
import logging

logger = logging.getLogger(__name__)


class BaseStorageClient(ABC):
    """Base class for all storage clients"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.storage_type = config.get('type', 'unknown')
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
        """Connect to storage"""
        self.connected = self.ssh.connect()
        return self.connected
    
    def disconnect(self):
        """Disconnect from storage"""
        self.ssh.disconnect()
        self.connected = False
    
    @abstractmethod
    def get_system_info(self) -> Optional[Dict[str, Any]]:
        """Get basic system information"""
        pass
    
    @abstractmethod
    def get_disk_info(self) -> Optional[Dict[str, Any]]:
        """Get disk information"""
        pass
    
    @abstractmethod
    def get_aggregate_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get aggregate/pool information"""
        pass
    
    @abstractmethod
    def get_volume_info(self) -> Optional[List[Dict[str, Any]]]:
        """Get volume information"""
        pass
    
    def get_performance_metrics(self) -> Optional[Dict[str, Any]]:
        """Get performance metrics (optional)"""
        return {
            'cpu_usage': 0,
            'iops': 0,
            'latency': 0,
            'throughput': 0
        }
    
    def _calculate_percent_used(self, size_str: str, available_str: str) -> int:
        """Calculate percentage used from size and available strings"""
        try:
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
                
                try:
                    return float(s)
                except:
                    return 0
            
            total_bytes = to_bytes(size_str)
            avail_bytes = to_bytes(available_str)
            
            if total_bytes > 0:
                used_bytes = total_bytes - avail_bytes
                percent = int((used_bytes / total_bytes) * 100)
                return max(0, min(100, percent))
            
        except Exception as e:
            logger.debug(f"Could not calculate percentage for {size_str}/{available_str}: {e}")
        
        return 0
