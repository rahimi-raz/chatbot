import pytz
import time
from datetime import datetime
from flask import request, jsonify, abort, Blueprint
from langchain_redis import RedisChatMessageHistory

from src.logger import logger
from src.auth import token_required
from src.metrics import *
from src.core.rag import embedding_rag
from src.core.rag import llm_rag
from src.core.rag.utils import chat_history
from src.core.llm import replicate
from src.core.db.oracle import insert_request_to_db,insert_response_to_db,insert_feedback_to_db
from src.core.db.redis import REDIS_URL,redis_client

router = Blueprint('chat', __name__)

#____________________________ chat_v3__________________________
#####################################################################
###                      question_flash                           ### 
#####################################################################

@router.route('/question_flash', methods=['POST'], endpoint='question_flash')
@token_required  # Use the decorator for authentication
def chat_api_emb():
    logger.info("***** Processing request with embedding v2 method******")
    start_time = time.time()
    business_id_label = "Unknown"

    try:
        #####################################################################
        ###                      validate input                           ### 
        #####################################################################
        data = request.json
        question = data.get('question')
        user_IP = data.get('user_IP')  
        conversation_id = data.get('conversation_id')
        business_id = data.get('business_id')
        request_timestamp = data.get('request_timestamp')  # this time comes from front
        user_id = data.get('user_id')
        tehran_tz = pytz.timezone('Asia/Tehran')  # Define Tehran 404

        # Validate required fields
        logger.info(f"***** Request Recived Object ****** {str(request.__dict__)}")
        if not all([question, user_IP, conversation_id, business_id, request_timestamp, user_id]):
            status = "unknown"
            business_id_label = business_id
            logger.error("Invalid input received in chat_emb.")
            status = "invalid_input"
            QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id).inc()
            return jsonify({'error': 'Invalid input'}), 400
        
        business_id = "fanoospfm_v2" if business_id == "fanoospfm" else business_id
        business_id = "abank_v2" if business_id == "abank" else business_id    
        date_format = '%Y-%m-%d %H:%M:%S'  # Define the format of the input string
        try:
            request_received_at = datetime.strptime(request_timestamp, date_format)   
        except ValueError as e:
            logger.error("Invalid timestamp format: %s", e)
            return jsonify({'error': 'Invalid timestamp format'}), 400
        logger.info("Required fields validated")

        #####################################################################
        ###                      insert req to db                         ### 
        #####################################################################
        response_sent_at = datetime.now(tehran_tz)
        request_id = insert_request_to_db(question, user_IP, conversation_id, business_id, response_sent_at, request_received_at,user_id,str(request.__dict__))
        logger.info("Request saved in db")

        #####################################################################
        ###                     generate response                         ### 
        #####################################################################
   
        response, hist, concatenated_prompts = embedding_rag.respond_to_request_with_embedding_rag(question,conversation_id, business_id)
        if response == '500':
            status = "Replicate Error"
            QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
            QUESTION_FLASH_FAILURES.labels(business_id=business_id_label).inc()
            return jsonify({'error': "متاسفانه در حال حاضر امکان پاسخگویی وجود ندارد. لطفا بعد از چند لحظه دوباره تلاش کنید \n "}), 100
        if response == "":
            response = "متاسفانه امکان پاسخگویی در این زمینه وجود ندارد."
            answer = ""
            relative_flag = "2" # the question is not related to the bussiness

            # Save the request and response to the database
            logger.info(f"***** Writing response to db: {response} *****")
            response_sent_at = datetime.now(tehran_tz)
            insert_response_to_db(request_id, concatenated_prompts, request_received_at, response_sent_at, answer, relative_flag)
            status = "no_chunks!"
            QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
            return jsonify({'answer': response ,'his': hist , "request_id" : request_id} )
    
        #####################################################################
        ###                   save successfull response                   ### 
        #####################################################################
        logger.info(f"***** Writing response to db: {response} *****")
        status = "success"
        QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
        relative_flag = "1" # the question is related to the bussiness
        response_sent_at = datetime.now(tehran_tz)
        insert_response_to_db(request_id, concatenated_prompts, request_received_at, response_sent_at,response,relative_flag)
        logger.info("***** Response sent successfully. *****")
        return jsonify({'answer': response , 'cat' : "flag_calls", 'his': hist , "request_id" : request_id} )

    except Exception as e:
        logger.exception("error : %s", e)
        status = "Other error"
        QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
        QUESTION_FLASH_FAILURES.labels(business_id=business_id_label).inc()
        return jsonify({'error': "متاسفانه در حال حاضر امکان پاسخگویی وجود ندارد. لطفا بعد از چند لحظه دوباره تلاش کنید ","except": str(e)}), 101
    finally:
        QUESTION_FLASH_DURATION.labels(status=status, business_id=business_id_label).observe(time.time() - start_time)
    

#####################################################################
###                        Financial KW                           ### 
#####################################################################

@router.route('/fin_kw', methods=['POST'], endpoint='fin_kw')
@token_required
def fin_kw():
    logger.info("***** Processing fin_kw request with embedding v2 method******")
    start_time = time.time()
    business_id_label = "Unknown"

    try:
        #####################################################################
        ###                      validate input                           ### 
        #####################################################################
        data = request.json
        question = data.get('question')
        user_IP = data.get('user_IP')  
        conversation_id =  "fin_knowledge_v2"  #data.get('conversation_id')
        business_id =  "fin_knowledge_v2"  #data.get('business_id')
        request_received_at = data.get('request_timestamp')  # this time comes from front
        user_id = data.get('user_id')
        tehran_tz = pytz.timezone('Asia/Tehran')  # Define Tehran 404

        # Validate required fields
        if not all([question, user_IP, conversation_id, business_id, request_received_at, user_id]):
            logger.error("Invalid input received.")
            return jsonify({'error': 'Invalid input'}), 400
        if business_id == "financial_knowledge":
            business_id = "fin_knowledge_v2"
        date_format = '%Y-%m-%d %H:%M:%S'  # Define the format of the input string
        try:
            request_received_at = datetime.strptime(request_received_at, date_format)   
        except ValueError as e:
            logger.error("Invalid timestamp format: %s", e)
            return jsonify({'error': 'Invalid timestamp format'}), 400
        logger.info("Required fields validated in FIN_KW")

        #####################################################################
        ###                      insert req to db                         ### 
        #####################################################################
        response_sent_at = datetime.now(tehran_tz)
        request_id = insert_request_to_db(question, user_IP, conversation_id, business_id, response_sent_at, request_received_at,user_id,str(request.__dict__))
        logger.info("FIN_KW Request saved in db")

        #####################################################################
        ###                     generate response                         ### 
        #####################################################################
   
        response, hist, concatenated_prompts = embedding_rag.respond_to_request_with_embedding_rag(question,conversation_id, business_id)
        if response == '500':
            status = "Replicate Error"
            QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
            QUESTION_FLASH_FAILURES.labels(business_id=business_id_label).inc()
            return jsonify({'error': "متاسفانه در حال حاضر امکان پاسخگویی وجود ندارد. لطفا بعد از چند لحظه دوباره تلاش کنید \n "}), 100
        if response == "":
            response = "متاسفانه امکان پاسخگویی در این زمینه وجود ندارد."
            answer = ""
            relative_flag = "2" # the question is not related to the bussiness

            # Save the request and response to the database
            logger.info(f"***** Writing response to db: {response} *****")
            response_sent_at = datetime.now(tehran_tz)
            insert_response_to_db(request_id, concatenated_prompts, request_received_at, response_sent_at, answer, relative_flag)
            status = "no_chunks!"
            QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
            return jsonify({'answer': response ,'his': hist , "request_id" : request_id} )
    
        #####################################################################
        ###                   save successfull response                   ### 
        #####################################################################
        logger.info(f"***** Writing response to db: {response} *****")
        status = "success"
        QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
        relative_flag = "1" # the question is related to the bussiness
        response_sent_at = datetime.now(tehran_tz)
        insert_response_to_db(request_id, concatenated_prompts, request_received_at, response_sent_at,response,relative_flag)
        logger.info("***** Response sent successfully. *****")
        return jsonify({'answer': response , 'cat' : "flag_calls", 'his': hist , "request_id" : request_id} )

    except Exception as e:
        logger.exception("error : %s", e)
        status = "Other error"
        QUESTION_FLASH_TOTAL.labels(status=status, business_id=business_id_label).inc()
        QUESTION_FLASH_FAILURES.labels(business_id=business_id_label).inc()
        return jsonify({'error': "متاسفانه در حال حاضر امکان پاسخگویی وجود ندارد. لطفا بعد از چند لحظه دوباره تلاش کنید ","except": str(e)}), 101
    finally:
        QUESTION_FLASH_DURATION.labels(status=status, business_id=business_id_label).observe(time.time() - start_time)

#####################################################################
###                         feedback                              ### 
#####################################################################
@router.route('/feedback', methods=['POST'], endpoint='feedback')
@token_required  # Use the decorator for authentication
def chat_feedback():
    logger.info("***** Processing FEEDBACK request ******")
    start_time = time.time()
    status = "unknown"
    is_correct_label = "unknown"

    try:
        data = request.json
        feedback = data.get('feedback')
        is_correct = data.get('is_correct')
        request_id = data.get('request_id')
        conversation_id = data.get('conversation_id')
        business_id = data.get('business_id')
        user_id = data.get('user_id')

        # Normalize `is_correct` to string
        if is_correct is not None:
            is_correct_label = str(bool(is_correct)).lower()


        if not all([request_id,conversation_id, business_id, user_id]):
            logger.error("Feedback Invalid input received.")
            status = "Feedback invalid_input"
            FEEDBACK_REQUESTS_TOTAL.labels(status=status, is_correct=is_correct_label).inc()
            return jsonify({'error': 'Invalid input'}), 400
        else:
            try:
                insert_feedback_to_db(request_id,feedback,is_correct,conversation_id,business_id)
                logger.info("Insert feedback successfully")
                status = "success"
                FEEDBACK_REQUESTS_TOTAL.labels(status=status, is_correct=is_correct_label).inc()
                return jsonify({'answer': "success"})
            except Exception as e:
                logger.exception("error : %s", e)
                status = "failure"
                FEEDBACK_REQUESTS_TOTAL.labels(status=status, is_correct=is_correct_label).inc()
                return jsonify({'error': "متاسفانه در حال حاضر امکان ثبت فیدبک وجود ندارد.","except": str(e)}), 500
    except Exception as e:
        logger.exception("error : %s", e)
        status = "failure"
        FEEDBACK_REQUESTS_TOTAL.labels(status=status, is_correct=is_correct_label).inc()
        return jsonify({'error': "متاسفانه در حال حاضر امکان ثبت فیدبک وجود ندارد.","except": str(e)}), 500
    finally:
        FEEDBACK_DURATION.labels(status=status).observe(time.time() - start_time)
  

#____________________________ chat_v1__________________________
#####################################################################
###                          chat                                 ### 
#####################################################################
@router.route('/question', methods=['POST'], endpoint='question')
@token_required  # Use the decorator for authentication
def api_replicate():
    em = " "
    try:
        data = request.json
        question = data.get('question')
        user_IP = data.get('user_IP')  
        conversation_id = data.get('conversation_id')
        business_id = data.get('business_id')
        request_timestamp = data.get('request_timestamp')  # this time comes from front
        user_id = data.get('user_id')

        # Validate required fields
        if not all([question, user_IP, conversation_id, business_id, request_timestamp, user_id]):
            logger.error("Invalid input received.")
            return jsonify({'error': 'Invalid input'}), 400

        history = RedisChatMessageHistory(
        session_id = conversation_id,
        redis_url = REDIS_URL,
        # key_prefix = business_id,
        ttl=3600,  # Set TTL to 1 hour
        # index_name="chat_index",
    )
        history.add_user_message(question)
        logger.info("***** Processing API request, and redis history chat ******")
        tehran_tz = pytz.timezone('Asia/Tehran')  # Define Tehran 404
        request_datetime = datetime.now(tehran_tz)  # Get the current time in Tehran timezone
        date_format = '%Y-%m-%d %H:%M:%S'  # Define the format of the input string

        try:
            request_timestamp = datetime.strptime(request_timestamp, date_format)   
        except ValueError as e:
            logger.error("Invalid timestamp format: %s", e)
            return jsonify({'error': 'Invalid timestamp format'}), 400
        with FIRST_CALL_TIME.time():
            answer1, response1_time,response_text = llm_rag.get_relevance_category(history,question, business_id)
        request_id = insert_request_to_db(question, user_IP, conversation_id, business_id, request_datetime, request_timestamp,user_id)
        response2_time = response1_time
        
        if answer1 and answer1.isdigit():
            logger.info({"Answer category": {answer1}})
            if int(answer1) < 200:
                answer1 = answer1
                answer2=llm_rag.find_answer(history,question, business_id, answer1)
                response2_time = datetime.now(tehran_tz)
                relative_flag = "1"
                answer2 = answer2[0]
            else:
                answer1 = "متاسفانه امکان پاسخگویی در این زمینه وجود ندارد."
                answer2 = ""
                relative_flag = "0"
                insert_response_to_db(request_id, answer1, response1_time, response2_time, answer2, relative_flag)
                logger.info("No answer available.")
                history.add_ai_message(answer1)
                hist = chat_history(history)
                return jsonify({'answer': "متاسفانه امکان پاسخگویی در این زمینه وجود ندارد.",'his': hist})
                # return jsonify({'answer': "متاسفانه امکان پاسخگویی در این زمینه وجود ندارد.",'his': hist , 'em' : em})
        else:
            answer1 = "خطا در پردازش سوال. لطفا دوباره تلاش کنید."
            answer2 = ""
            relative_flag = "2"
            insert_response_to_db(request_id, answer1, response1_time, response2_time, answer2, relative_flag)
            logger.error("Error processing question.")
            history.add_ai_message(answer1)
            hist = chat_history(history)
            return jsonify({'answer': "خطا در پردازش سوال. لطفا دوباره تلاش کنید.",'his': hist} )

        response_text = ''.join(answer2)
        # Save the request and response to the database
        insert_response_to_db(request_id, answer1, response1_time, response2_time, answer2, relative_flag)
        history.add_ai_message(response_text)
        logger.info("**** END API call . Response sent successfully.*****")
        hist = chat_history(history)
        return jsonify({'answer': response_text , 'cat' : answer1, 'his': hist} )

    except Exception as e:
        logger.exception("error : %s", e)
        return jsonify({'error': "متاسفانه در حال حاضر امکان پاسخگویی وجود ندارد. لطفا بعد از چند لحظه دوباره تلاش کنید"}), 500
    
