import pytz
from datetime import datetime
from src.logger import logger
from src.core.db.redis import read_prompt_from_redis
from src.metrics import *
from src.core.llm import replicate
from src.core.rag.utils import chat_history

def get_relevance_category(history,question,business_id):
    """Check if the question is relevant to the application and find the most similar question."""
    logger.info(f"START Getting relevance category for question: {question}")
    p = read_prompt_from_redis(business_id,flag_call="rag_first_call")
    p = p['prompt_text'].iloc[0]#.replace('QQQ', '\"%s\"')
    tehran_tz = pytz.timezone('Asia/Tehran')  # Define Tehran timezone
    res_datetime = datetime.now(tehran_tz)  # Get the current time in Tehran timezone
    his = chat_history(history)
    prompt = f"{his}\n" + p  #question
    flag = 1   # this flag is for state that use llm rag in seprate call (call one)
    system_prompt = "You are a helpful QA assistant and your response is just Number"
    max_tokens = 5
    response_text,cat = replicate.manual_call(prompt,system_prompt,max_tokens,flag)
    logger.info(f"ENDING FIND Relevance category result:{response_text,cat}, datetime: {res_datetime}")
    return cat, res_datetime,response_text

def find_answer(history,question,business_id,answer1):
    """Find the most similar question from the dataset."""
    logger.info(f"START Finding most similar answer for: {question}")
    p = read_prompt_from_redis(business_id,flag_call=f"rag_text_{answer1}")
    rag = p['prompt_text'].iloc[0]
    p = read_prompt_from_redis(business_id,flag_call="second_call")
    p = p['prompt_text'].iloc[0].replace('QQQ1', '\"%s\"').replace('QQQ2', '%s')
   
    his = chat_history(history)
    prompt = f"{his}\n" + p % (rag,question)
    flag = 2  # specified call 2 which means find answer 
    max_tokens = 512
    system_prompt = "You are a intelligent QA assistant about a mobile bank application. do not mention that you use text to find answer."
    output = replicate.manual_call(prompt, system_prompt,max_tokens,flag)
    if output:
        logger.info(f"Found answer: {output} for {question}")
        return output
    else:
        logger.warning("No suitable answer found in secondcall.")
        return "متاسفانه پاسخ مناسبی پیدا نشد."


    
