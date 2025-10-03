from flask import request, abort

from src.logger import logger
from src.core.db.redis import redis_client
import pandas as pd

#####################################################################
###                      Authentication                           ### 
#####################################################################

# Decorators for authentication

def token_required(f):
    def decorator(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token or not token.startswith('Bearer '):
            logger.warning("Unauthorized access attempt.")
            abort(403)
        api_token = token.split(" ")[1]
        data = request.json
        business_name = data.get('business_name')
        # Check the database for the api_key
        try:
            key = f"user:{business_name}"
            cached_users = redis_client.hgetall(key)
            df_chb_user = pd.DataFrame([cached_users])
            api_key = df_chb_user['api_key'].iloc[0]
            if api_key != api_token:
                logger.warning(f"Invalid API token for business: {business_name}")
                abort(403)
        except IndexError:
            logger.warning(f"Business name not found: {business_name}")
            abort(403)
        return f(*args, **kwargs)
    return decorator

def admin_acess(f):
    def decorator(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token or not token.startswith('Bearer '):
            logger.warning("Unauthorized access attempt.")
            abort(403)
        api_token = token.split(" ")[1]
        data = request.json
        business_name = data.get('business_name')
           
        # Check the database for the api_key
        try:
            key = f"user:{business_name}"
            cached_users = redis_client.hgetall(key)
            df_chb_user = pd.DataFrame([cached_users])
            api_key = df_chb_user['api_key'].iloc[0]
            role_id = df_chb_user['role_id'].iloc[0]
            if api_key != api_token:
                logger.warning(f"Invalid API token for business: {business_name}")
                abort(403)
            if role_id != "0000" or business_name != "admin":
                logger.warning(f"You are not Admin!") 
                abort(403)
        except IndexError:
            logger.warning(f"Business name not found: {business_name}")
            abort(403)
        return f(*args, **kwargs)
    return decorator

def role_0000_acess(f):
    def decorator(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token or not token.startswith('Bearer '):
            logger.warning("Unauthorized access attempt.")
            abort(403)
        api_token = token.split(" ")[1]
        data = request.form
        business_name = data.get('business_name')
        if business_name is None:
            logger.warning(f"business_name is not set")
            abort(403)
        logger.info(f"User: {business_name} Send request")
        
        # Check the database for the api_key
        try:
            key = f"user:{business_name}"
            cached_users = redis_client.hgetall(key)
            df_chb_user = pd.DataFrame([cached_users])
            api_key = df_chb_user['api_key'].iloc[0]
            role_id = df_chb_user['role_id'].iloc[0]
            if api_key != api_token:
                logger.warning(f"Invalid API token for business: {business_name}")
                abort(403)
            if role_id != "0000":
                logger.warning(f"You dont have access!") 
                abort(403)
        except IndexError:
            logger.warning(f"Business name not found: {business_name}")
            abort(403)
        
        return f(*args, **kwargs)
    return decorator
