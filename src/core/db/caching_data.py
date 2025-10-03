import time
from src.core.db.oracle import session,Prompt, Chb_user, Embeddings
from src.core.db.redis import redis_client
from src.logger import logger 
from src.metrics import *

def cache_prompts(business_id: str = None):
    """Cache prompts from the database into Redis and remove stale keys.
    If business_id is provided, only cache/update for that business.
    If business_id is None, cache/update for all businesses.
    """
    scope = "single" if business_id else "all"
    start_time = time.time()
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
        CACHE_PROMPTS_TOTAL.labels(status="success", business_scope=scope).inc()

    except Exception as e:
        logger.error("An error occurred while caching/updating prompts: %s", str(e))
        CACHE_PROMPTS_TOTAL.labels(status="failure", business_scope=scope).inc()
    finally:
        duration = time.time() - start_time
        CACHE_PROMPTS_DURATION.labels(business_scope=scope).observe(duration)
   
def cache_users():
    """Cache users from the database into Redis and remove stale keys."""
    logger.info("Caching users from the database into Redis and removing stale keys.")
    start_time = time.time()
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
        CACHE_USERS_TOTAL.labels(status="success").inc()

    except Exception as e:
        logger.error("An error occurred while caching/updating users: %s", str(e))
        CACHE_USERS_TOTAL.labels(status="failure").inc()
    finally:
        duration = time.time() - start_time
        CACHE_USERS_DURATION.observe(duration)

def cache_embeddings(business_id: str = None):
    """Cache embeddings from the database into Redis and remove stale keys.
    If business_id is provided, only cache/update for that business.
    If business_id is None, cache/update for all businesses.
    """
    scope = "single" if business_id else "all"
    start_time = time.time()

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
        CACHE_EMBEDDINGS_TOTAL.labels(status="success", business_scope=scope).inc()

    except Exception as e:
        logger.error("An error occurred while caching/updating embeddings: %s", str(e))
        CACHE_EMBEDDINGS_TOTAL.labels(status="failure", business_scope=scope).inc()
    
    finally:
        duration = time.time() - start_time
        CACHE_EMBEDDINGS_DURATION.labels(business_scope=scope).observe(duration)
