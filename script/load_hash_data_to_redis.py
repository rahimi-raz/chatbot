# load_data_to_redis.py

import os
import logging
import redis
import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, CLOB, TIMESTAMP
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
import cx_Oracle
import platform

if platform.platform().split('-')[0] == 'Windows':
    cx_Oracle.init_oracle_client(lib_dir=r"C:\oracle\instantclient-basic-windows.x64-23.4.0.24.05\instantclient_23_4")

# Initialize logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Create a file handler
file_handler = logging.FileHandler('load_data.log')
file_handler.setLevel(logging.INFO)

# Create a console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Create a formatter and set it for both handlers
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# Add the handlers to the logger
logger.addHandler(file_handler)
logger.addHandler(console_handler)

REDIS_HOST = os.environ['REDIS_HOST']
REDIS_PORT = os.environ['REDIS_PORT']
# Initialize Redis client
redis_client = redis.StrictRedis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)

# Define the base class for declarative class definitions
Base = declarative_base()

# Database connection details
DB_USERNAME = os.environ['DB_USERNAME']
DB_PASSWORD = os.environ['DB_PASSWORD']
DB_DSN = os.environ['DB_DSN']

# Create the SQLAlchemy engine
engine = create_engine(f"oracle+cx_oracle://{DB_USERNAME}:{DB_PASSWORD}@{DB_DSN}")

# Create a session
Session = sessionmaker(bind=engine)
session = Session()

class Prompt(Base):
    __tablename__ = 'prompt'
    id = Column(Integer, primary_key=True, autoincrement=True)
    business_id = Column(String(20))
    flag_call = Column(String(22))
    prompt_text = Column(CLOB)
    c_date = Column(TIMESTAMP)
    u_date = Column(TIMESTAMP)

class Chb_user(Base):
    __tablename__ = 'chb_user'
    id = Column(Integer, primary_key=True, autoincrement=True)
    business_name = Column(String(255))
    role_id = Column(String)
    api_key = Column(String)
    replicate_token = Column(String)
    c_date = Column(TIMESTAMP)
    u_date = Column(TIMESTAMP)

class Embeddings(Base):
    __tablename__ = 'embeddings'
    id = Column(Integer, primary_key=True, autoincrement=True)
    business_id = Column(String(22))
    chunk = Column(String(22))
    vector = Column(CLOB)
    c_date = Column(TIMESTAMP)
    u_date = Column(TIMESTAMP)

def cache_prompts(business_id: str = None):
    """Cache prompts from the database into Redis and remove stale keys.
    If business_id is provided, only cache/update for that business.
    If business_id is None, cache/update for all businesses.
    """
    if business_id:
        logger.info(f"Caching prompts for business_id: {business_id} from the database into Redis and removing stale keys.")
        prompts = session.query(Prompt).filter(Prompt.business_id == business_id).all()
        redis_key_prefix = f"prompt:{business_id}:"
    else:
        logger.info("Caching all prompts from the database into Redis and removing stale keys.")
        prompts = session.query(Prompt).all()
        redis_key_prefix = "prompt:"

    try:
        current_keys = set()
        for p in prompts:
            key = f"prompt:{p.business_id}:{p.flag_call}"
            redis_client.hset(key, mapping={
                'id': str(p.id),  # Ensure all values are strings for Redis
                'prompt_text': p.prompt_text,
                'c_date': p.c_date.isoformat() if p.c_date else None,
                'u_date': p.u_date.isoformat() if p.u_date else None
            })
            current_keys.add(key)

        # Identify and delete stale keys
        all_prompt_keys = redis_client.keys(f"{redis_key_prefix}*")
        stale_keys = set(all_prompt_keys) - current_keys
        if stale_keys:
            redis_client.delete(*stale_keys)
            logger.info(f"Deleted {len(stale_keys)} stale prompt keys from Redis.")

        logger.info(f"Cached/updated {len(prompts)} prompts into Redis.")

    except Exception as e:
        logger.error("An error occurred while caching/updating prompts: %s", str(e))
   
def cache_users():
    """Cache users from the database into Redis and remove stale keys."""
    logger.info("Caching users from the database into Redis and removing stale keys.")
    try:
        users = session.query(Chb_user).all()
        current_keys = set()
        for u in users:
            key = f"user:{u.business_name}"
            redis_client.hset(key, mapping={
                'id': str(u.id),
                'role_id': u.role_id,
                'api_key': u.api_key,
                'replicate_token': u.replicate_token,
                'c_date': u.c_date.isoformat() if u.c_date else None,
                'u_date': u.u_date.isoformat() if u.u_date else None
            })
            current_keys.add(key)

        # Identify and delete stale keys
        all_user_keys = redis_client.keys("user:*")
        stale_keys = set(all_user_keys) - current_keys
        if stale_keys:
            redis_client.delete(*stale_keys)
            logger.info(f"Deleted {len(stale_keys)} stale user keys from Redis.")

        logger.info(f"Cached/updated {len(users)} users into Redis.")

    except Exception as e:
        logger.error("An error occurred while caching/updating users: %s", str(e))

def cache_embeddings(business_id: str = None):
    """Cache embeddings from the database into Redis and remove stale keys.
    If business_id is provided, only cache/update for that business.
    If business_id is None, cache/update for all businesses.
    """
    if business_id:
        logger.info(f"Caching embeddings for business_id: {business_id} from the database into Redis and removing stale keys.")
        embeddings = session.query(Embeddings).filter(Embeddings.business_id == business_id).all()
        redis_key_prefix = f"embedding:{business_id}:"
    else:
        logger.info("Caching all embeddings from the database into Redis and removing stale keys.")
        embeddings = session.query(Embeddings).all()
        redis_key_prefix = "embedding:"

    try:
        current_keys = set()
        for e in embeddings:
            key = f"embedding:{e.business_id}:{e.chunk}"
            redis_client.hset(key, mapping={
                'id': str(e.id),
                'vector': e.vector,
                'c_date': e.c_date.isoformat() if e.c_date else None,
                'u_date': e.u_date.isoformat() if e.u_date else None
            })
            current_keys.add(key)

        # Identify and delete stale keys
        all_embedding_keys = redis_client.keys(f"{redis_key_prefix}*")
        stale_keys = set(all_embedding_keys) - current_keys
        if stale_keys:
            redis_client.delete(*stale_keys)
            logger.info(f"Deleted {len(stale_keys)} stale embedding keys from Redis.")

        logger.info(f"Cached/updated {len(embeddings)} embeddings into Redis.")

    except Exception as e:
        logger.error("An error occurred while caching/updating embeddings: %s", str(e))


if __name__ == "__main__":
    # for_bussiness = "abank_v2"
    # cache_prompts(for_bussiness)
    # cache_users()
    # cache_embeddings(for_bussiness)
    cache_prompts()
    cache_users()
    cache_embeddings()