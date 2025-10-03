import os
import time
import pytz
import numpy as np
from datetime import datetime
import faiss
from typing import Optional, Dict
import struct
import pandas as pd
from sqlalchemy import event,text,create_engine

from src.logger import logger
from src.core.db.redis import read_embeddings_from_redis, read_business_id_from_embeddinggs_redis, read_prompt_from_redis, read_prompts_from_redis
from src.core.db.oracle import engine
from src.core.llm import replicate
from src.core.rag.utils import chat_history
from src.core.db.redis import REDIS_URL,redis_client, get_history_object_redis

directory = "models"
if not os.path.exists(directory):
    os.makedirs(directory)
os.environ['HF_HOME'] = './models'
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('Snowflake/snowflake-arctic-embed-l-v2.0')

def parse_vector(hex_str):  
    # Convert hex string to bytes  
    byte_data = bytes.fromhex(hex_str)  # Convert the hex string to bytes  
    # Unpack the bytes to a list of floats (assuming each vector has 1024 dimensions)  
    vector = list(struct.unpack('1024f', byte_data))  
    return np.array(vector).astype('float32')  # Return as a float32 numpy array  

def create_faiss_index(vector_dimension, index_type='IndexFlatL2', hnsw_params=None):
    """
    Creates a Faiss index based on the specified type and parameters.

    Args:
        vector_dimension (int): The dimension of the vectors to be indexed.
        index_type (str, optional): The type of Faiss index to create.
            Defaults to 'IndexFlatL2'.
        hnsw_params (dict, optional): Parameters for HNSW index (if applicable).
            Defaults to None.  If None and index_type is HNSW, default
            parameters are used.

    Returns:
        faiss.Index: The created Faiss index.

    Raises:
        ValueError: If an unsupported index type is specified.
    """
    if index_type == 'IndexFlatL2':
        index = faiss.IndexFlatL2(vector_dimension)
    elif index_type == 'IndexFlatIP':
        index = faiss.IndexFlatIP(vector_dimension)
    elif index_type == 'IndexHNSW':
        if hnsw_params is None:
            # Default HNSW parameters
            index = faiss.IndexHNSW(vector_dimension, 32)  # Example: M=32
        else:
            # Use user-provided HNSW parameters
            M = hnsw_params.get('M', 32)  # Default M if not provided
            efConstruction = hnsw_params.get('efConstruction', 64) # Default efConstruction
            index = faiss.IndexHNSW(vector_dimension, M)
            index.hnsw.efConstruction = efConstruction
    elif index_type == 'IndexIVFFlat':
        nlist = 100  # Number of partitions, adjust as needed
        index = faiss.IndexIVFFlat(faiss.IndexFlatL2(vector_dimension), vector_dimension, nlist)
    elif index_type == 'IndexIVFPQ':
        nlist = 100  # Number of partitions
        m = 8      # number of subquantizers
        index = faiss.IndexIVFPQ(faiss.IndexFlatL2(vector_dimension), vector_dimension, nlist, m, 8)
    elif index_type == 'IndexLSH':
        index = faiss.IndexLSH(vector_dimension, 16) # Example: 16-bit hash
    # Add other index types here as needed
    else:
        raise ValueError(f"Unsupported index type: {index_type}")
    return index   

def create_vector_index_for_all_business(index_type='IndexFlatL2',  hnsw_params=None):
    business_ids = read_business_id_from_embeddinggs_redis()
    # Table name
    table_name = "embeddings"  # Replace with your actual table name

   # Initialize dictionaries to hold DataFrames and indices
    dataframes = {}
    indices = {}
    
    for business_id in business_ids:
        logger.info(f"Creating vector index for business_id: {business_id}")
        
        # SQL statement
        query = text(f"SELECT * FROM {table_name} WHERE business_id = :business_id")
        
        # Execute the query and pass the parameter 'business_id'
        try:
            df = pd.read_sql(query, engine, params={'business_id': business_id})

            if df.empty:
                logger.warning(f"No data found for business_id: {business_id}")
                continue  # Skip if no data is found

            # Apply vector parsing to your DataFrame  
            df['vector'] = df['vector'].apply(parse_vector)  

            # Create the Faiss index  
            vector_dimension = df['vector'][0].shape[0]  # Get the vector dimension from the first vector  
            index = create_faiss_index(vector_dimension, index_type, hnsw_params)

            # Convert the DataFrame's vector column to an appropriate NumPy array and add to Faiss index  
            vectors = np.vstack(df['vector'].values)  # Shape should be (num_vectors, vector_dimension)  
            index.add(vectors)  # Add vectors to the index 

            # Store the DataFrame and index
            dataframes[business_id] = df[['chunk']]  # Store DataFrame
            indices[business_id] = index  # Store corresponding index
            
        except Exception as e:
            logger.error(f"An error occurred while processing business_id {business_id}: {e}")
    return dataframes,indices

df_project , index_project = create_vector_index_for_all_business(index_type='IndexFlatL2')

def get_relevance_category_with_embeddings(question,business_id):
    """Check if the question is relevant to the application and find the most similar question."""
    logger.info(f"Getting relevance category for question: {question}")
    # p = read_prompt_from_redis(business_id,flag_call="rag_first_call")
    document_embeddings = read_embeddings_from_redis(business_id)

    tehran_tz = pytz.timezone('Asia/Tehran')  # Define Tehran timezone
    res_datetime = datetime.now(tehran_tz)  # Get the current time in Tehran timezone

    # Calculate chunk number with embeddings
    threshold = 0.15
    
    # Compute cosine similarity scores
    query_embedding = model.encode(question, prompt_name="query")
    scores = model.similarity(query_embedding, document_embeddings).squeeze()
    max_index = np.argmax(scores)
    top_doc_number = max_index + 1
    top_score = scores[max_index]
    chunk_number = 300 if top_score < threshold else top_doc_number.item()
    em = " "
    logger.info(f"Relevance category result:{chunk_number}, datetime: {res_datetime} , question : {question} , sentiment : {em}")
    return chunk_number, res_datetime , em

def get_top_k_categories_with_embeddings(question, index, chunks, top_k = 5, threshold: Optional[float] = None):
    query_vector = model.encode(question, prompt_name="query")
    query_vector = np.array([query_vector]).astype('float32')
    distances, indices = index.search(query_vector, top_k)

    if isinstance(index, faiss.IndexFlatL2): #TODO add simillar distance measures here
        if threshold is None:
            threshold = 10000000
        index_mask =  distances.squeeze() < threshold
    elif isinstance(index, faiss.IndexFlatIP): #TODO add simillar score measures here
        if threshold is None:
            threshold = 0
        index_mask =  distances.squeeze() > threshold
    else:
        raise ValueError(f"Unsupported index type for distance-based filtering: {type(index)}")

    # top_rows =  # Get the corresponding rows from DataFrame 
    indices = indices[0, index_mask]
    logger.info(f"CHUNKS return >>>> : {chunks.iloc[indices].values.tolist()}")
    logger.info(f"Distances return >>>> : {distances.squeeze()[index_mask]}")
    return chunks.iloc[indices].values.tolist()


def find_answer(history,question,business_id,concat_text):
    logger.info(f"START Finding answer for: {question}")
    p = read_prompt_from_redis(business_id,flag_call="second_call")
    his = chat_history(history)
    history.add_user_message(question)
    p = p['prompt_text'].iloc[0].replace('QQQ1', concat_text).replace('QQQ2',question).replace('HHH1',his)
    prompt = p
    max_tokens = 512
    system_prompt = "You are a intelligent QA assistant about a mobile bank application. do not mention that you use text to find answer."
    output = replicate.lib_call(prompt, system_prompt,max_tokens)
    if output and output != '500':
        logger.info(f"Found answer: {output} for {question}")
        return output
    else:
        logger.warning("No suitable answer found in secondcall.")
        # return ".متاسفانه پاسخ مناسبی پیدا نشد. لطفا مجدد تلاش کنید"
        return "500"
    
def respond_to_request_with_embedding_rag(question,conversation_id, business_id):
    logger.info("***** Fetching related chunks from db ******")
    t11 = time.time()
    # Get all chunks data for bussiness_id   
    index = index_project[business_id]
    chunks = df_project[business_id]
    flag_calls = get_top_k_categories_with_embeddings(question,index, chunks,top_k=5)
    concatenated_prompts = read_prompts_from_redis(business_id, flag_calls)
        
    logger.info(f"***** Related chunks fetched in time : {time.time()-t11}  ******")                
    logger.info(f"***** Related chunks: {flag_calls} *****")
    
    logger.info("***** Start Generating response with embedding rag method******") 
    history = get_history_object_redis(conversation_id)
    t11 = time.time()
    if concatenated_prompts:
        logger.info(f"***** Final prompt created *****")
        response=find_answer(history,question, business_id,concatenated_prompts)
    else:
        logger.info("***** There is no related chunk in the text ******") 
        response =""
        
    history.add_ai_message(response)
    hist = chat_history(history)
    return response, hist, concatenated_prompts 