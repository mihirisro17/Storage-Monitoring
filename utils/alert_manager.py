import logging
from typing import Dict, List, Any
from datetime import datetime

logger = logging.getLogger(__name__)

class AlertManager:
    """Manages storage alerts and notifications"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """Initialize alert manager with optional config"""
        self.alerts: List[Dict[str, Any]] = []
        
        # Load thresholds from config or use defaults
        if config and 'alerts' in config:
            alert_config = config['alerts']
            self.alert_thresholds = {
                'disk_usage': alert_config.get('disk_usage_threshold', 80),
                'volume_usage': alert_config.get('volume_usage_threshold', 80),
                'aggregate_usage': alert_config.get('aggregate_usage_threshold', 80),
                'disk_failure': alert_config.get('disk_failure_threshold', 1)
            }
        else:
            # Default thresholds
            self.alert_thresholds = {
                'disk_usage': 80,
                'volume_usage': 80,
                'aggregate_usage': 80,
                'disk_failure': 1
            }
        
        logger.info(f"AlertManager initialized with thresholds: {self.alert_thresholds}")
    
    def clear_alerts(self):
        """Clear all existing alerts before new collection"""
        self.alerts = []
        logger.info("Cleared all existing alerts")
    
    def check_storage_health(self, storage_data: Dict[str, Any]):
        """Check storage health and generate alerts"""
        storage_name = storage_data.get('name', 'Unknown')
        
        # Check disk failures
        if storage_data.get('disk_info'):
            failed_disks = storage_data['disk_info'].get('failed_disks', [])
            if len(failed_disks) > 0:
                for disk in failed_disks:
                    self.add_alert(
                        storage=storage_name,
                        component=f"Disk {disk.get('name', 'Unknown')}",
                        message=f"Disk failure detected",
                        severity='CRITICAL'
                    )
        
        # Check aggregate usage
        if storage_data.get('aggregates'):
            for agg in storage_data['aggregates']:
                usage = agg.get('used_percent', 0)
                agg_name = agg.get('name', 'Unknown')
                
                if usage >= 95:
                    self.add_alert(
                        storage=storage_name,
                        component=f"Aggregate {agg_name}",
                        message=f"Aggregate {agg_name} is {usage}% full (Critical)",
                        severity='CRITICAL'
                    )
                elif usage >= self.alert_thresholds['aggregate_usage']:
                    self.add_alert(
                        storage=storage_name,
                        component=f"Aggregate {agg_name}",
                        message=f"Aggregate {agg_name} is {usage}% full (Warning)",
                        severity='WARNING'
                    )
        
        # Check volume usage
        if storage_data.get('volumes'):
            for vol in storage_data['volumes']:
                usage = vol.get('used_percent', 0)
                vol_name = vol.get('name', 'Unknown')
                
                if usage >= 95:
                    self.add_alert(
                        storage=storage_name,
                        component=f"Volume {vol_name}",
                        message=f"Volume {vol_name} is {usage}% full (Critical)",
                        severity='CRITICAL'
                    )
                elif usage >= self.alert_thresholds['volume_usage']:
                    self.add_alert(
                        storage=storage_name,
                        component=f"Volume {vol_name}",
                        message=f"Volume {vol_name} is {usage}% full (Warning)",
                        severity='WARNING'
                    )
    
    def add_alert(self, storage: str, component: str, message: str, severity: str = 'WARNING'):
        """Add a new alert"""
        # Check for duplicate alerts (same storage, component, severity)
        duplicate = False
        for alert in self.alerts:
            if (alert['storage'] == storage and 
                alert['component'] == component and 
                alert['severity'] == severity):
                duplicate = True
                break
        
        if not duplicate:
            alert = {
                'storage': storage,
                'component': component,
                'message': message,
                'severity': severity,
                'timestamp': datetime.now().isoformat()
            }
            self.alerts.append(alert)
            logger.warning(f"New alert: {message}")
    
    def get_alerts(self) -> List[Dict[str, Any]]:
        """Get all active alerts"""
        return self.alerts
    
    def get_alert_summary(self) -> Dict[str, int]:
        """Get summary of alerts by severity"""
        summary = {
            'CRITICAL': 0,
            'WARNING': 0,
            'INFO': 0
        }
        
        for alert in self.alerts:
            severity = alert.get('severity', 'INFO')
            if severity in summary:
                summary[severity] += 1
        
        return summary
    
    def clear_storage_alerts(self, storage_name: str):
        """Clear alerts for a specific storage"""
        self.alerts = [a for a in self.alerts if a['storage'] != storage_name]
        logger.info(f"Cleared alerts for {storage_name}")
