import os
import redis
import struct 
import pandas as pd
from src.logger import logger
import numpy as np
from langchain_redis import RedisChatMessageHistory

REDIS_HOST = os.environ['REDIS_HOST']
REDIS_PORT = os.environ['REDIS_PORT']
# Initialize Redis client
redis_client = redis.StrictRedis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)

REDIS_URL =  f"redis://{REDIS_HOST}:{REDIS_PORT}"

def read_prompt_from_redis(business_id,flag_call):
    logger.info("Reading prompt from Redis cache for business ID: %s and flag_call: %s", business_id, flag_call)
    
    # Construct the unique key based on business_id and flag_call
    key = f"prompt:{business_id}:{flag_call}"
    
    # Fetch the specific prompt from Redis
    cached_prompt = redis_client.hgetall(key)
    
    if cached_prompt:
        # Decode the values if necessary and convert to a DataFrame
        prompt_df = pd.DataFrame([cached_prompt])
        logger.info("Prompt found for business ID: %s and flag_call: %s", business_id, flag_call)
        return prompt_df
    else:
        logger.warning("No prompt found for business ID: %s and flag_call: %s", business_id, flag_call)
        return pd.DataFrame()  # Return an empty DataFrame if not available

def read_prompts_from_redis(business_id, flag_calls):
    # Initialize an empty string to concatenate prompt_texts
    concatenated = ""
    for flag_call in flag_calls:
        key = f"prompt:{business_id}:{flag_call[0]}"
        logger.info(f"Embedding key: {key}")
        prompt_data = redis_client.hgetall(key)
        if prompt_data and 'prompt_text' in prompt_data:
            concatenated += prompt_data['prompt_text']
        else:
            logger.warning(f"Missing prompt or key for {key}")
    return concatenated

def read_embeddings_from_redis(business_id):
    logger.info("Reading embeddings from Redis cache for business ID: %s", business_id)
    matching_hashes = []
    cursor = 0  # Cursor for the SCAN command
    try:
        while True:
            cursor, keys = redis_client.scan(cursor, match="embedding*")  # Use SCAN with a match pattern
            for key in keys:
                # For each matching key, retrieve the hash
                hash_data = redis_client.hgetall(key)

                # Select relevant fields to include in the DataFrame
                # Assuming the fields are 'id', 'vector', 'c_date', and 'u_date'
                if 'id' in hash_data and 'vector' in hash_data and 'c_date' in hash_data and 'u_date' in hash_data:
                    matching_hashes.append({
                        'id': hash_data['id'],
                        'vector': hash_data['vector'],
                        'c_date': hash_data['c_date'],
                        'u_date': hash_data['u_date']
                    })

                # # Stop if we have collected enough rows
                # if len(matching_hashes) >= max_rows:
                #     break

            if cursor == 0 :    #   or len(matching_hashes) >= max_rows:   If the cursor is 0, we've scanned all keys
                break

    except Exception as e:
        print(f"An error occurred: {e}")


    vectors = []

# Iterate over the records and extract the vectors
    
    sorted_data = sorted(matching_hashes, key=lambda x: x['id'])
    for record in sorted_data:
        # print(record)
        # Convert the stored hex string back to bytes and unpack to float list
        byte_data = bytes.fromhex(record['vector'])  # Assuming the vector is stored as a hex string
        vector = list(struct.unpack('1024f', byte_data))
        vectors.append(vector)

# Convert the list of vectors to a NumPy array
    ndarray_float32 = np.array(vectors).astype('float32') 
    return ndarray_float32

def read_business_id_from_embeddinggs_redis():
    logger.info("Reading business id from embeddings from Redis cache")
    """Retrieve unique business IDs from Redis embeddings and return them as a set."""

    try:
       keys = redis_client.keys('embedding:*')
       split_keys = [key.split(':') for key in keys]
       business = [item[1] for item in split_keys]
       unique_business = set(business)
       return unique_business
    except Exception as e:
        logger.error(f"An error occurred for Reading business id: {e}")
        return None


def get_history_object_redis(conversation_id):
    # Save user history in db
    history = RedisChatMessageHistory(
        session_id = conversation_id,
        redis_url = REDIS_URL,
        ttl=1800, 
        )  
    return history
