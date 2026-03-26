import logging
from typing import Dict, Any
from storage_clients.base_client import BaseStorageClient
from storage_clients.netapp_client import NetAppClient
from storage_clients.fusion_client import FusionClient
from storage_clients.infortrend_snmp_client import InfortrendSNMPClient  # Changed

logger = logging.getLogger(__name__)


class StorageClientFactory:
    """Factory to create appropriate storage client based on type"""
    
    @staticmethod
    def create_client(config: Dict[str, Any]) -> BaseStorageClient:
        """Create and return appropriate storage client"""
        storage_type = config.get('type', 'netapp').lower()
        
        logger.info(f"Creating client for storage type: {storage_type}")
        
        if storage_type == 'netapp':
            return NetAppClient(config)
        elif storage_type == 'fusion':
            return FusionClient(config)
        elif storage_type == 'infortrend':
            logger.info("Using SNMP client for Infortrend storage")
            return InfortrendSNMPClient(config)  # Changed
        else:
            logger.warning(f"Unknown storage type '{storage_type}', defaulting to NetApp")
            return NetAppClient(config)
