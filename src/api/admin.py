import os
import time
import json
from flask import request, jsonify, Blueprint
from werkzeug.utils import secure_filename
from datetime import datetime

from src.logger import logger
from src.auth import admin_acess, role_0000_acess
from src.metrics import *
from src.core.db.caching_data import cache_embeddings,cache_users,cache_prompts
from src.core.db.oracle import Prompt, Embeddings, insert_records, delete_prompt_records, delete_embedding_records
from src.core.rag.embedding_rag import model
from src.preprocess import load_doc

router = Blueprint('admin', __name__)
#####################################################################
###                         Admin APIs                            ### 
#####################################################################

@router.route('/sync_data', methods=['POST'],endpoint='sync_data')
@admin_acess  # needs admin Authentication
def sync_oracle_with_redis():
    logger.info("***** Syncing data started ******")
    logger.info(f"***** Incomming request : {str(request.__dict__)} ******")

    # business_name used for authentication
    # business_id used for data filtering
    data = request.json
    business_id = data.get('business_id')
    scope = "business" if business_id else "all"
    start_time = time.time()
    try:
        if business_id: # filter data based on business id if defined
            cache_prompts(business_id)
            cache_users()
            cache_embeddings(business_id)
            logger.info(f"***** Data synced successfully for {business_id} !!! ******")
        else: # update all data otherwise
            cache_prompts()
            cache_users()
            cache_embeddings()
            logger.info("***** All data synced successfully!!! ******")
        SYNC_DATA_REQUESTS_TOTAL.labels(status="success", scope=scope).inc()
        return jsonify({'answer': "Your request completed successfully!"}), 200
    except Exception as e:
        logger.exception("error : %s", e)
        SYNC_DATA_REQUESTS_TOTAL.labels(status="failure", scope=scope).inc()
        return jsonify({'error': "An error occurred while syncing data!","except": str(e)}), 500
    
    finally:
        duration = time.time() - start_time
        SYNC_DATA_DURATION.labels(scope=scope).observe(duration)
    
@router.route('/upload_doc_with_emb', methods=['POST'],endpoint='upload_doc_with_emb')
@role_0000_acess  # needs role 0000 Authentication
def load_doc_to_oracle_with_embeddings():
    data = request.form
    logger.info(f"recived upload request for {data.get('business_id')}!")
    # Get file from request
    try:
        if 'file' not in request.files:
            logger.info("No file part")
            return jsonify({'error': "No file part!"}), 400
        file = request.files['file']
        if file.filename == '':
            logger.info("No selected file")
            return jsonify({'error': "No selected file"}), 400
        filename = secure_filename(file.filename)
        filepath = os.path.join('./',filename)
        file.save(filepath)

       
        business_id = data.get('business_id')
        # Get rag patterns from request, or an empty dict if section not found
        rag_patterns = data.get('rag_patterns', {})
        if isinstance(rag_patterns, str):
            try:
                rag_patterns = json.loads(rag_patterns)
            except json.JSONDecodeError:
                logger.info("Invalid rag_patterns JSON")
                return jsonify({'error': "Invalid rag_patterns JSON"}), 400

        # Load and Preprocess Document Data
        doc_df = load_doc(filepath, rag_patterns)
        print(f"Loaded {len(doc_df)} documents.")
        os.remove(filepath)    

        # Delete existing Prompt records
        delete_prompt_records(business_id, flag_call_prefix="rag_text")

        # Prepare and Insert new Prompt records
        prompt_records = []
        for _, row in doc_df.iterrows():
            prompt_records.append(
                Prompt(
                    flag_call=row['chunk'],
                    prompt_text=row['prompt'],
                    business_id=business_id,
                    c_date=datetime.now(),
                    u_date=datetime.now()
                )
            )
        insert_records(prompt_records, "Prompt")

        # Generate Embeddings
        logger.info("Generating embeddings...")
        document_embeddings = model.encode(doc_df['prompt'].tolist())
        logger.info(f"Generated embeddings for {len(document_embeddings)} documents.")

        # Delete existing Embedding records
        delete_embedding_records(business_id, chunk_prefix="rag_tex")

        # Prepare and Insert new Embedding records
        embedding_records = []
        for embedding, chunk in zip(document_embeddings, doc_df['chunk']):
            embedding_records.append(
                Embeddings(
                    chunk=chunk,
                    vector=embedding,
                    business_id=business_id,
                    c_date=datetime.now(),
                    u_date=datetime.now()
                )
            )
        insert_records(embedding_records, "Embedding")
        logger.info("\nScript finished successfully.")
        return jsonify({'answer': "Your request finished successfully."}), 200

    except Exception as e:
        logger.exception("error : %s", e)
        return jsonify({'error': "An internal error occurred."}), 500



    


