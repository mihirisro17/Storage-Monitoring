import paramiko
import time
import logging
from typing import Optional, Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SSHHandler:
    """Handle SSH connections to NetApp storage systems"""
    
    def __init__(self, hostname: str, username: str, password: str = None, 
                 ssh_key_path: str = None, port: int = 22, timeout: int = 30):
        self.hostname = hostname
        self.username = username
        self.password = password
        self.ssh_key_path = ssh_key_path
        self.port = port
        self.timeout = timeout
        self.client = None
        
    def connect(self) -> bool:
        """Establish SSH connection"""
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            logger.info(f"Attempting to connect to {self.hostname}:{self.port} as {self.username}")
            
            if self.ssh_key_path:
                key = paramiko.RSAKey.from_private_key_file(self.ssh_key_path)
                self.client.connect(
                    self.hostname, 
                    port=self.port,
                    username=self.username,
                    pkey=key,
                    timeout=self.timeout
                )
            else:
                self.client.connect(
                    self.hostname,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    timeout=self.timeout,
                    look_for_keys=False,
                    allow_agent=False
                )
            
            logger.info(f"Successfully connected to {self.hostname}")
            return True
            
        except paramiko.AuthenticationException as e:
            logger.error(f"Authentication failed for {self.hostname}: {str(e)}")
            return False
        except paramiko.SSHException as e:
            logger.error(f"SSH error connecting to {self.hostname}: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Failed to connect to {self.hostname}: {str(e)}")
            return False

    
    def execute_command(self, command: str) -> Optional[str]:
        """Execute command on remote storage"""
        try:
            if not self.client:
                if not self.connect():
                    return None
            
            stdin, stdout, stderr = self.client.exec_command(command, timeout=self.timeout)
            output = stdout.read().decode('utf-8')
            error = stderr.read().decode('utf-8')
            
            if error and not output:
                logger.error(f"Command error on {self.hostname}: {error}")
                return None
                
            return output
            
        except Exception as e:
            logger.error(f"Error executing command on {self.hostname}: {str(e)}")
            return None
    
    def disconnect(self):
        """Close SSH connection"""
        if self.client:
            self.client.close()
            logger.info(f"Disconnected from {self.hostname}")
