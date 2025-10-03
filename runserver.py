
import os
import subprocess
from  flask_cors import CORS
from flask import Flask, request
import requests, time
from prometheus_client import make_wsgi_app
from werkzeug.middleware.dispatcher import DispatcherMiddleware

from src.logger import logger
from src.metrics import *
from src.api import chat, admin, entity, voice2text


# Initialize Flask app and Swagger
app = Flask(__name__)
# app.config["DEBUG"] = True
CORS(app, resources={
    r"/*": {
        "origins": "*",
        "methods": ["HEAD", "OPTIONS", "GET", "POST", "PUT", "DELETE", "TRACE"],
        "supports_credentials": True
    }
})

### Add routes
app.register_blueprint(chat.router,url_prefix="/api")
app.register_blueprint(admin.router,url_prefix="/admin")
app.register_blueprint(entity.router)
app.register_blueprint(voice2text.router)

### Add Metrics api 
app.wsgi_app = DispatcherMiddleware(app.wsgi_app, {"/metrics": make_wsgi_app()})

def instrumented_requests_get(url, *args, **kwargs):
    start_time = time.time()
    response = requests.get(url, *args, **kwargs)
    duration = time.time() - start_time
    API_REQUEST_TIME.labels(api_endpoint=url).observe(duration)
    return response

@app.before_request
def before_request():
    request.start_time = time.time()

@app.after_request
def after_request(response):
    latency = time.time() - request.start_time
    route = request.path.split('?')[0]  # Remove query params for cleaner labels
    REQUEST_LATENCY.labels(request.path).observe(latency)
    REQUEST_COUNT.labels(request.method, request.path).inc()
    return response

@app.route('/')
def hello_world():
    return 'chatbot....'

@app.route('/health')
def health():
    return 'OK', 200

def run_startup_script():
    """Function to execute your script."""
    try:
        subprocess.run(["python", "script/load_hash_data_to_redis.py"], check=True)
        # If it is an executable
        # subprocess.run([""], check=True)
        print("Startup script executed successfully!")
    except subprocess.CalledProcessError as e:
        print(f"Error running startup script: {e}")

with app.app_context():
    run_startup_script()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)




