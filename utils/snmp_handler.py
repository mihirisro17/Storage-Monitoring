import subprocess
import logging
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)


class SNMPHandler:
    """Handle SNMP connections using snmpwalk command"""
    
    def __init__(self, hostname: str, community: str = 'public', port: int = 161, timeout: int = 5):
        self.hostname = hostname
        self.community = community
        self.port = port
        self.timeout = timeout
    
    def get(self, oid: str) -> Optional[str]:
        """Get single OID value using snmpget"""
        try:
            cmd = [
                'snmpget',
                '-v2c',
                '-c', self.community,
                '-t', str(self.timeout),
                f'{self.hostname}:{self.port}',
                oid
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout + 2)
            
            if result.returncode == 0:
                # Parse output: "OID = TYPE: value"
                output = result.stdout.strip()
                if '=' in output:
                    parts = output.split('=', 1)
                    if len(parts) > 1:
                        value_part = parts[1].strip()
                        # Remove type prefix (e.g., "STRING: ", "INTEGER: ")
                        if ':' in value_part:
                            value = value_part.split(':', 1)[1].strip()
                            # Remove quotes
                            value = value.strip('"')
                            return value
                        return value_part
                return output
            else:
                logger.debug(f"SNMP get failed: {result.stderr}")
                return None
                
        except Exception as e:
            logger.error(f"SNMP get error for {oid}: {str(e)}")
            return None
    
    def walk(self, oid: str, max_time: int = 60) -> List[tuple]:
        """Walk OID tree using snmpwalk with timeout"""
        results = []
        try:
            cmd = [
                'snmpwalk',
                '-v2c',
                '-c', self.community,
                '-t', str(self.timeout),
                '-r', '1',  # Only 1 retry
                f'{self.hostname}:{self.port}',
                oid
            ]
            
            logger.info(f"Walking OID {oid} on {self.hostname}...")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=max_time)
            
            if result.returncode == 0:
                # Parse output lines
                for line in result.stdout.strip().split('\n'):
                    if not line.strip():
                        continue
                    if '=' in line:
                        parts = line.split('=', 1)
                        if len(parts) == 2:
                            oid_str = parts[0].strip()
                            value_part = parts[1].strip()
                            
                            # Remove type prefix
                            if ':' in value_part:
                                value = value_part.split(':', 1)[1].strip()
                                value = value.strip('"')
                            else:
                                value = value_part
                            
                            results.append((oid_str, value))
                
                logger.info(f"SNMP walk completed: {len(results)} results")
            else:
                logger.warning(f"SNMP walk returned error: {result.stderr[:200]}")
                
        except subprocess.TimeoutExpired:
            logger.warning(f"SNMP walk timed out after {max_time}s for OID {oid}")
        except Exception as e:
            logger.error(f"SNMP walk error for {oid}: {str(e)}")
        
        return results
    
    def bulk_walk(self, oid: str) -> List[tuple]:
        """Use snmpbulkwalk for faster retrieval"""
        results = []
        try:
            cmd = [
                'snmpbulkwalk',
                '-v2c',
                '-c', self.community,
                '-t', str(self.timeout),
                '-r', '1',
                '-Cn0',  # No repeaters
                '-Cr50',  # Max 50 repetitions
                f'{self.hostname}:{self.port}',
                oid
            ]
            
            logger.info(f"Bulk walking OID {oid}...")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0:
                for line in result.stdout.strip().split('\n'):
                    if not line.strip():
                        continue
                    if '=' in line:
                        parts = line.split('=', 1)
                        if len(parts) == 2:
                            oid_str = parts[0].strip()
                            value_part = parts[1].strip()
                            
                            if ':' in value_part:
                                value = value_part.split(':', 1)[1].strip()
                                value = value.strip('"')
                            else:
                                value = value_part
                            
                            results.append((oid_str, value))
                
                logger.info(f"Bulk walk completed: {len(results)} results")
                
        except subprocess.TimeoutExpired:
            logger.warning(f"SNMP bulk walk timed out")
        except Exception as e:
            logger.error(f"SNMP bulk walk error: {str(e)}")
        
        return results
    
    def get_multiple(self, oids: List[str]) -> Dict[str, str]:
        """Get multiple OID values"""
        results = {}
        for oid in oids:
            value = self.get(oid)
            if value:
                results[oid] = value
        return results
