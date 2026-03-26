import yaml
import logging
from typing import Dict, List, Any
import os
from datetime import datetime
import shutil

logger = logging.getLogger(__name__)

class ConfigManager:
    """Manage storage configuration file"""
    
    def __init__(self, config_path: str = 'config.yaml'):
        self.config_path = config_path
        self.backup_dir = 'config/backups'
        os.makedirs(self.backup_dir, exist_ok=True)
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        try:
            with open(self.config_path, 'r') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading config: {str(e)}")
            return {}
    
    def save_config(self, config: Dict[str, Any]) -> bool:
        """Save configuration to YAML file"""
        try:
            # Create backup first
            self._create_backup()
            
            with open(self.config_path, 'w') as f:
                yaml.dump(config, f, default_flow_style=False, sort_keys=False)
            
            logger.info("Configuration saved successfully")
            return True
        except Exception as e:
            logger.error(f"Error saving config: {str(e)}")
            return False
    
    def _create_backup(self):
        """Create backup of current config"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_path = os.path.join(self.backup_dir, f'config_backup_{timestamp}.yaml')
            shutil.copy2(self.config_path, backup_path)
            logger.info(f"Config backup created: {backup_path}")
            
            # Keep only last 10 backups
            self._cleanup_old_backups()
        except Exception as e:
            logger.warning(f"Failed to create backup: {str(e)}")
    
    def _cleanup_old_backups(self, keep_count: int = 10):
        """Remove old backup files, keep only recent ones"""
        try:
            backups = sorted([
                os.path.join(self.backup_dir, f) 
                for f in os.listdir(self.backup_dir) 
                if f.startswith('config_backup_')
            ])
            
            if len(backups) > keep_count:
                for old_backup in backups[:-keep_count]:
                    os.remove(old_backup)
                    logger.info(f"Removed old backup: {old_backup}")
        except Exception as e:
            logger.warning(f"Failed to cleanup backups: {str(e)}")
    
    def add_storage(self, storage_config: Dict[str, Any]) -> bool:
        """Add new storage system"""
        try:
            config = self.load_config()
            
            # Check if storage with same name already exists
            existing_names = [s['name'] for s in config.get('storages', [])]
            if storage_config['name'] in existing_names:
                logger.error(f"Storage '{storage_config['name']}' already exists")
                return False
            
            # Add new storage
            if 'storages' not in config:
                config['storages'] = []
            
            config['storages'].append(storage_config)
            
            return self.save_config(config)
        except Exception as e:
            logger.error(f"Error adding storage: {str(e)}")
            return False
    
    def update_storage(self, storage_name: str, updated_config: Dict[str, Any]) -> bool:
        """Update existing storage system"""
        try:
            config = self.load_config()
            
            # Find and update storage
            storages = config.get('storages', [])
            for i, storage in enumerate(storages):
                if storage['name'] == storage_name:
                    # Preserve name if not provided
                    if 'name' not in updated_config:
                        updated_config['name'] = storage_name
                    
                    storages[i] = updated_config
                    config['storages'] = storages
                    return self.save_config(config)
            
            logger.error(f"Storage '{storage_name}' not found")
            return False
        except Exception as e:
            logger.error(f"Error updating storage: {str(e)}")
            return False
    
    def delete_storage(self, storage_name: str) -> bool:
        """Delete storage system"""
        try:
            config = self.load_config()
            
            # Remove storage
            storages = config.get('storages', [])
            original_count = len(storages)
            
            config['storages'] = [s for s in storages if s['name'] != storage_name]
            
            if len(config['storages']) == original_count:
                logger.error(f"Storage '{storage_name}' not found")
                return False
            
            return self.save_config(config)
        except Exception as e:
            logger.error(f"Error deleting storage: {str(e)}")
            return False
    
    def toggle_storage(self, storage_name: str, enabled: bool) -> bool:
        """Enable or disable storage system"""
        try:
            config = self.load_config()
            
            # Find and toggle storage
            storages = config.get('storages', [])
            for storage in storages:
                if storage['name'] == storage_name:
                    storage['enabled'] = enabled
                    return self.save_config(config)
            
            logger.error(f"Storage '{storage_name}' not found")
            return False
        except Exception as e:
            logger.error(f"Error toggling storage: {str(e)}")
            return False
    
    def get_storage(self, storage_name: str) -> Dict[str, Any]:
        """Get single storage configuration"""
        config = self.load_config()
        storages = config.get('storages', [])
        
        for storage in storages:
            if storage['name'] == storage_name:
                return storage
        
        return None
    
    def validate_storage_config(self, storage_config: Dict[str, Any]) -> tuple[bool, str]:
        """Validate storage configuration"""
        required_fields = ['name', 'type', 'hostname', 'username']
        
        for field in required_fields:
            if field not in storage_config or not storage_config[field]:
                return False, f"Missing required field: {field}"
        
        # Validate type
        valid_types = ['netapp', 'infortrend', 'dell', 'hpe']
        if storage_config['type'] not in valid_types:
            return False, f"Invalid storage type. Must be one of: {', '.join(valid_types)}"
        
        # Validate port
        port = storage_config.get('port', 22)
        if not isinstance(port, int) or port < 1 or port > 65535:
            return False, "Invalid port number"
        
        # Check password or ssh_key_path
        if not storage_config.get('password') and not storage_config.get('ssh_key_path'):
            return False, "Either password or ssh_key_path must be provided"
        
        return True, "Valid configuration"
