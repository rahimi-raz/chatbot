import logging
import os
import json
import requests
from datetime import datetime
from pythonjsonlogger import jsonlogger

# -------------------------------
# Setup log directory & log file
# -------------------------------
BASE_DIR =  os.path.abspath(os.getcwd())  # Safe fallback if __file__ is undefined
LOG_DIR = os.path.join(BASE_DIR, 'logs')
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure logs/ exists

LOG_FILE = os.path.join(LOG_DIR, 'app.log')

# -------------------------------
# Define logger
# -------------------------------
logger = logging.getLogger("fluentbit")
logger.setLevel(logging.DEBUG)

# -------------------------------
# Formatters
# -------------------------------
json_formatter = jsonlogger.JsonFormatter('%(asctime)s - %(levelname)s - %(fields)s - %(message)s')
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

# -------------------------------
# Console Handler
# -------------------------------
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.DEBUG)
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

# -------------------------------
# File Handler
# -------------------------------
file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(json_formatter)
logger.addHandler(file_handler)

# -------------------------------
# Fluent Bit HTTP Handler
# -------------------------------
SERVICE_NAME = os.getenv("FLUENTBIT_SERVICENAME", "dev")
# SERVICE_NAME = {{ 'ServiceName':'{ENVIRONMENT}' }}
# SERVICE_NAME = os.getenv("service_name") 

class ServiceNameFilter(logging.Filter):
    def filter(self, record):
        record.fields = f"{{ 'ServiceName':'{SERVICE_NAME}' }}" #SERVICE_NAME
        return True

class FluentBitHTTPHandler(logging.Handler):
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.session = requests.Session()
        self.headers = {'Content-Type': 'application/json'}

    def emit(self, record):
        log_payload = {
            "asctime": datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S,%f")[:-3],
            "levelname": record.levelname,
            "fields": {"ServiceName": SERVICE_NAME},
            "message": record.getMessage()
        }
        try:
            self.session.post(self.url, headers=self.headers, data=json.dumps(log_payload))
        except Exception as e:
            pass

# Attach Fluent Bit handler
logger.addFilter(ServiceNameFilter())

fluent_url = "http://develop-fluent-bit.fluent-bit-develop.svc:2024"
http_handler = FluentBitHTTPHandler(fluent_url)
http_handler.setLevel(logging.INFO)
http_handler.setFormatter(json_formatter)
logger.addHandler(http_handler)
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# Test log to confirm setup
logger.info("Logging system initialized.")