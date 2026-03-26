from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
import yaml
import logging
from datetime import datetime
from typing import Dict, List, Any
import os
from storage_factory import StorageClientFactory
from utils.alert_manager import AlertManager
from utils.config_manager import ConfigManager


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load configuration
with open('config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# After loading config
config_manager = ConfigManager('config.yaml')

# Filter only enabled storage systems
STORAGE_CONFIG = [s for s in config.get('storages', []) if s.get('enabled', True)]

if not STORAGE_CONFIG:
    logger.error("No enabled storage systems configured in config.yaml!")
    exit(1)

logger.info(f"Loaded configuration for {len(STORAGE_CONFIG)} enabled storage systems")

# Log disabled storages
disabled_storages = [s['name'] for s in config.get('storages', []) if not s.get('enabled', True)]
if disabled_storages:
    logger.info(f"Disabled storage systems (will be skipped): {', '.join(disabled_storages)}")


# Initialize Flask app
app = Flask(
    __name__,
    static_url_path='/static',
    static_folder='static',
    template_folder='templates'
)
CORS(app)

# Global data storage
storage_systems = []
alert_manager = AlertManager(config)
scheduler = BackgroundScheduler()


def collect_storage_data(storage_config: Dict[str, Any]) -> Dict[str, Any]:
    """Collect data from a single storage system"""
    try:
        logger.info(f"Collecting data from {storage_config['name']} (Type: {storage_config['type']})")
        
        # Create storage client - FIXED: Use StorageClientFactory
        client = StorageClientFactory.create_client(storage_config)
        
        # Connect to storage
        if not client.connect():
            logger.error(f"Failed to connect to {storage_config['name']}")
            return {
                'name': storage_config['name'],
                'hostname': storage_config['hostname'],
                'type': storage_config['type'],
                'status': 'offline',
                'error': 'Connection failed',
                'description': storage_config.get('description', ''),
                'disk_info': {
                    'total_disks': 0,
                    'healthy_disks': 0,
                    'failed_disks': [],
                    'spare_disks': [],
                    'disks': [],
                    'disk_types': {},
                    'disk_by_aggregate': {}
                },
                'aggregates': [],
                'volumes': [],
                'system_info': None,
                'avg_usage': 0
            }
        
        # Get system info
        system_info = client.get_system_info()
        
        # Get disk info
        disk_info = client.get_disk_info()
        if not disk_info:
            disk_info = {
                'total_disks': 0,
                'healthy_disks': 0,
                'failed_disks': [],
                'spare_disks': [],
                'disks': [],
                'disk_types': {},
                'disk_by_aggregate': {}
            }
        
        # Get aggregate info
        aggregates = client.get_aggregate_info()
        if not aggregates:
            aggregates = []
        
        # Get volume info
        volumes = client.get_volume_info()
        if not volumes:
            volumes = []
        
        # Calculate average usage
        avg_usage = 0
        if volumes and len(volumes) > 0:
            total_usage = sum(v.get('used_percent', 0) for v in volumes)
            avg_usage = total_usage / len(volumes)
        
        storage_data = {
            'name': storage_config['name'],
            'hostname': storage_config['hostname'],
            'type': storage_config['type'],
            'status': 'online',
            'description': storage_config.get('description', ''),
            'system_info': system_info,
            'disk_info': disk_info,
            'aggregates': aggregates,
            'volumes': volumes,
            'avg_usage': round(avg_usage, 1)
        }
        
        # Check health and generate alerts
        alert_manager.check_storage_health(storage_data)
        
        # Disconnect
        client.disconnect()
        
        logger.info(f"✓ Successfully collected data from {storage_config['name']}")
        
        return storage_data
        
    except Exception as e:
        logger.error(f"Error collecting data from {storage_config['name']}: {str(e)}", exc_info=True)
        return {
            'name': storage_config['name'],
            'hostname': storage_config['hostname'],
            'type': storage_config['type'],
            'status': 'error',
            'error': str(e),
            'description': storage_config.get('description', ''),
            'disk_info': {
                'total_disks': 0,
                'healthy_disks': 0,
                'failed_disks': [],
                'spare_disks': [],
                'disks': [],
                'disk_types': {},
                'disk_by_aggregate': {}
            },
            'aggregates': [],
            'volumes': [],
            'system_info': None,
            'avg_usage': 0
        }

@app.route(f"{config['app']['base_path']}/api/storages/all")
def get_all_storages_config():
    """Get all storage configurations including disabled ones"""
    all_storages = []
    for storage_config in config.get('storages', []):
        all_storages.append({
            'name': storage_config['name'],
            'type': storage_config['type'],
            'hostname': storage_config['hostname'],
            'enabled': storage_config.get('enabled', True),
            'description': storage_config.get('description', '')
        })
    
    return jsonify({
        'success': True,
        'storages': all_storages,
        'enabled_count': len([s for s in all_storages if s['enabled']]),
        'disabled_count': len([s for s in all_storages if not s['enabled']])
    })


def collect_all_storage_data():
    """Collect data from all enabled storage systems"""
    global storage_systems
    
    logger.info("=" * 80)
    logger.info("Starting storage data collection cycle")
    logger.info("=" * 80)
    
    # Clear old alerts before new collection
    alert_manager.clear_alerts()
    
    results = []
    
    for storage_config in STORAGE_CONFIG:
        # Double-check if enabled (safety check)
        if not storage_config.get('enabled', True):
            logger.info(f"Skipping disabled storage: {storage_config['name']}")
            continue
        
        data = collect_storage_data(storage_config)
        results.append(data)
    
    storage_systems = results
    
    logger.info("=" * 80)
    logger.info(f"Collection cycle complete. Collected data from {len(results)} storage systems")
    logger.info(f"Active alerts: {len(alert_manager.get_alerts())}")
    alert_summary = alert_manager.get_alert_summary()
    logger.info(f"Alert summary - Critical: {alert_summary['CRITICAL']}, Warning: {alert_summary['WARNING']}")
    logger.info("=" * 80)



# API Routes
@app.route(f"{config['app']['base_path']}/")
def index():
    """Render main dashboard"""
    return render_template('index.html', config=config, base_path=config['app']['base_path'])


@app.route(f"{config['app']['base_path']}/api/storages")
def get_storages():
    """Get all storage systems data"""
    return jsonify({
        'success': True,
        'data': storage_systems,
        'timestamp': datetime.now().isoformat()
    })


@app.route(f"{config['app']['base_path']}/api/storage/<storage_name>")
def get_storage(storage_name):
    """Get specific storage system data"""
    storage = next((s for s in storage_systems if s['name'] == storage_name), None)
    
    if storage:
        return jsonify({
            'success': True,
            'data': storage,
            'timestamp': datetime.now().isoformat()
        })
    else:
        return jsonify({
            'success': False,
            'error': 'Storage not found'
        }), 404


@app.route(f"{config['app']['base_path']}/api/alerts")
def get_alerts():
    """Get all active alerts"""
    try:
        alerts = alert_manager.get_alerts()
        summary = alert_manager.get_alert_summary()
        
        logger.debug(f"API: Returning {len(alerts)} alerts - Summary: {summary}")
        
        return jsonify({
            'success': True,
            'alerts': alerts,
            'summary': summary
        })
    except Exception as e:
        logger.error(f"Error getting alerts: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e),
            'alerts': [],
            'summary': {'CRITICAL': 0, 'WARNING': 0, 'INFO': 0}
        })


@app.route(f"{config['app']['base_path']}/api/alerts/<alert_id>", methods=['DELETE'])
def clear_alert(alert_id):
    """Clear a specific alert"""
    try:
        # Implement alert clearing logic if needed
        return jsonify({
            'success': True,
            'message': 'Alert cleared'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/refresh", methods=['POST'])
def refresh_data():
    """Manually trigger data refresh"""
    try:
        collect_all_storage_data()
        return jsonify({
            'success': True,
            'message': 'Data refreshed',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"Error refreshing data: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/health")
def health_check():
    """Health check endpoint"""
    return jsonify({
        'success': True,
        'status': 'healthy',
        'storages_monitored': len(storage_systems),
        'active_alerts': len(alert_manager.get_alerts()),
        'timestamp': datetime.now().isoformat()
    })


@app.route(f"{config['app']['base_path']}/api/debug/<storage_name>")
def debug_storage(storage_name):
    """Debug endpoint to see raw SSH output"""
    storage_config = next((s for s in STORAGE_CONFIG if s['name'] == storage_name), None)
    
    if not storage_config:
        return jsonify({'error': 'Storage not found'}), 404
    
    try:
        client = StorageClientFactory.create_client(storage_config)
        
        if not client.connect():
            return jsonify({'error': 'Failed to connect'}), 500
        
        # Get raw outputs
        debug_data = {}
        
        if storage_config['type'] == 'netapp':
            debug_data = {
                'volume_show': client.ssh.execute_command("vol show"),
                'aggr_show': client.ssh.execute_command("aggr show"),
                'disk_show': client.ssh.execute_command("disk show"),
                'system_version': client.ssh.execute_command("version")
            }
        elif storage_config['type'] == 'infortrend':
            debug_data = {
                'system_info': client.ssh.execute_command("ShowSys"),
                'disk_info': client.ssh.execute_command("ShowPd"),
                'volume_info': client.ssh.execute_command("ShowLV")
            }
        
        client.disconnect()
        
        return jsonify({
            'success': True,
            'storage': storage_name,
            'type': storage_config['type'],
            'raw_output': debug_data
        })
        
    except Exception as e:
        logger.error(f"Debug error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500



# ============================================
# STORAGE MANAGEMENT API ENDPOINTS
# ============================================

@app.route(f"{config['app']['base_path']}/api/storages/config", methods=['GET'])
def get_storage_configs():
    """Get all storage configurations (including disabled)"""
    try:
        all_config = config_manager.load_config()
        storages = all_config.get('storages', [])
        
        # Remove sensitive data (passwords)
        safe_storages = []
        for storage in storages:
            safe_storage = storage.copy()
            if 'password' in safe_storage:
                safe_storage['password'] = '***HIDDEN***'
            safe_storages.append(safe_storage)
        
        return jsonify({
            'success': True,
            'storages': safe_storages,
            'count': len(storages)
        })
    except Exception as e:
        logger.error(f"Error getting storage configs: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/storages/config/<storage_name>", methods=['GET'])
def get_storage_config(storage_name):
    """Get single storage configuration"""
    try:
        storage = config_manager.get_storage(storage_name)
        
        if not storage:
            return jsonify({
                'success': False,
                'error': 'Storage not found'
            }), 404
        
        # Remove password for security
        safe_storage = storage.copy()
        if 'password' in safe_storage:
            safe_storage['password'] = '***HIDDEN***'
        
        return jsonify({
            'success': True,
            'storage': safe_storage
        })
    except Exception as e:
        logger.error(f"Error getting storage config: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/storages/config", methods=['POST'])
def create_storage():
    """Create new storage system"""
    try:
        storage_config = request.json
        
        # Validate configuration
        is_valid, message = config_manager.validate_storage_config(storage_config)
        if not is_valid:
            return jsonify({
                'success': False,
                'error': message
            }), 400
        
        # Set defaults
        storage_config.setdefault('enabled', True)
        storage_config.setdefault('port', 22)
        storage_config.setdefault('timeout', 30)
        storage_config.setdefault('description', '')
        
        # Add storage
        if config_manager.add_storage(storage_config):
            logger.info(f"Created new storage: {storage_config['name']}")
            
            # Reload configuration
            reload_configuration()
            
            return jsonify({
                'success': True,
                'message': 'Storage created successfully',
                'storage': storage_config
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to create storage'
            }), 500
            
    except Exception as e:
        logger.error(f"Error creating storage: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/storages/config/<storage_name>", methods=['PUT'])
def update_storage(storage_name):
    """Update existing storage system"""
    try:
        updated_config = request.json
        
        # Validate configuration
        is_valid, message = config_manager.validate_storage_config(updated_config)
        if not is_valid:
            return jsonify({
                'success': False,
                'error': message
            }), 400
        
        # Update storage
        if config_manager.update_storage(storage_name, updated_config):
            logger.info(f"Updated storage: {storage_name}")
            
            # Reload configuration
            reload_configuration()
            
            return jsonify({
                'success': True,
                'message': 'Storage updated successfully',
                'storage': updated_config
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to update storage or storage not found'
            }), 500
            
    except Exception as e:
        logger.error(f"Error updating storage: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/storages/config/<storage_name>", methods=['DELETE'])
def delete_storage(storage_name):
    """Delete storage system"""
    try:
        # Delete storage
        if config_manager.delete_storage(storage_name):
            logger.info(f"Deleted storage: {storage_name}")
            
            # Reload configuration
            reload_configuration()
            
            return jsonify({
                'success': True,
                'message': 'Storage deleted successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to delete storage or storage not found'
            }), 404
            
    except Exception as e:
        logger.error(f"Error deleting storage: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/storages/config/<storage_name>/toggle", methods=['POST'])
def toggle_storage_status(storage_name):
    """Enable or disable storage system"""
    try:
        data = request.json
        enabled = data.get('enabled', True)
        
        if config_manager.toggle_storage(storage_name, enabled):
            logger.info(f"Toggled storage '{storage_name}' to {'enabled' if enabled else 'disabled'}")
            
            # Reload configuration
            reload_configuration()
            
            return jsonify({
                'success': True,
                'message': f"Storage {'enabled' if enabled else 'disabled'} successfully",
                'enabled': enabled
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to toggle storage or storage not found'
            }), 404
            
    except Exception as e:
        logger.error(f"Error toggling storage: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route(f"{config['app']['base_path']}/api/storages/test-connection", methods=['POST'])
def test_storage_connection():
    """Test connection to storage system"""
    try:
        storage_config = request.json
        
        # Validate configuration
        is_valid, message = config_manager.validate_storage_config(storage_config)
        if not is_valid:
            return jsonify({
                'success': False,
                'error': message
            }), 400
        
        # Test connection
        client = StorageClientFactory.create_client(storage_config)
        
        if client.connect():
            system_info = client.get_system_info()
            client.disconnect()
            
            return jsonify({
                'success': True,
                'message': 'Connection successful',
                'system_info': system_info
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to connect to storage system'
            }), 500
            
    except Exception as e:
        logger.error(f"Error testing connection: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def reload_configuration():
    """Reload configuration and update STORAGE_CONFIG"""
    global config, STORAGE_CONFIG
    
    try:
        # Reload config file
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        # Update enabled storage list
        STORAGE_CONFIG = [s for s in config.get('storages', []) if s.get('enabled', True)]
        
        logger.info(f"Configuration reloaded: {len(STORAGE_CONFIG)} enabled storage systems")
        
        # Trigger immediate data collection for new/updated storages
        collect_all_storage_data()
        
    except Exception as e:
        logger.error(f"Error reloading configuration: {str(e)}")




def init_scheduler():
    """Initialize and start the background scheduler"""
    logger.info("Initializing scheduler...")
    
    # Initial data collection
    logger.info("Starting initial data collection cycle")
    collect_all_storage_data()
    
    # Schedule periodic data collection
    collection_interval = config.get('collection_interval', 300)
    
    scheduler.add_job(
        func=collect_all_storage_data,
        trigger="interval",
        seconds=collection_interval,
        id='collect_storage_data',
        name='Collect storage data',
        replace_existing=True
    )
    
    scheduler.start()
    logger.info(f"Scheduler started with {collection_interval}s interval")


if __name__ == '__main__':
    try:
        init_scheduler()
        
        app.run(
            host=config['app']['host'],
            port=config['app']['port'],
            debug=config['app']['debug'],
            threaded=True
        )
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logger.info("Application shut down gracefully")
    except Exception as e:
        logger.error(f"Application error: {str(e)}", exc_info=True)
        scheduler.shutdown()
