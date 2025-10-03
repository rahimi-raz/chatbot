import os
import replicate
import requests, json, time
from replicate.exceptions import ModelError,ReplicateError

from src.logger import logger
from src.metrics import *
replicate = replicate.Client(api_token=os.environ["REPLICATE_API_TOKEN"])


def manual_call(prompt,system_prompt,max_tokens,flag):

    url = "https://api.replicate.com/v1/models/meta/meta-llama-3-70b-instruct/predictions"

    # Prepare the headers
    REPLICATE_API_TOKEN = os.environ['REPLICATE_API_TOKEN']
    # REPLICATE_API_TOKEN = os.environ["AB_CHB"]

    if flag == 1:
        headers = {
        "Authorization": f"Bearer {REPLICATE_API_TOKEN}",
        "Content-Type": "application/json",
        "Prefer": "wait"

    }
    else :
        headers = {
        "Authorization": f"Bearer {REPLICATE_API_TOKEN}",
        "Content-Type": "application/json", 
        "Prefer": "wait = 60"}
    # Prepare the payload
    data = {
        # "stream": False,
        "input":{
        "seed": 42,
        "top_k": 0,
        "top_p": 0.95,
        "prompt": prompt,
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "system_prompt": system_prompt,
        "length_penalty": 1,
        "stop_sequences": "<|end_of_text|>,<|eot_id|>",
        "prompt_template": "<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n{system_prompt}<|eot_id|><|start_header_id|>user<|end_header_id|>\n\n{prompt}<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n",
        "presence_penalty": 0,
        "log_performance_metrics": False
    }
    }
 
    response = requests.post(url, headers=headers, data=json.dumps(data))
    logger.info(f"*** replicate predict Response: {response}, {type(response)}")  
    get_str = json.loads(response.text)['urls']['get']
    logger.info(f"*** replicate predict Response: {get_str}, {type(get_str)}")
    response = requests.get(get_str, headers=headers)
    result = ''.join(json.loads(response.text)['output'])


    logger.info(f"==== Response: {result}, {type(result)}")
    if flag == 1:
        cat = result.split(",")[0].split(":")[-1]
        cat = cat.strip().replace('"', '')
        logger.info(f"***CAT**** {cat}")
        response_text = None
    else:
        cat = "300"
        response_text = result
    logger.info(f"***result****{result}")
    # end =  time.time()
    logger.info(f"End of cal_manual_first_replicate func")
    return response_text,cat
        
def lib_call(prompt,system_prompt,max_tokens):
    REPLICATE_API_TOKEN = os.environ['REPLICATE_API_TOKEN']
    model_name = "meta/llama-4-maverick-instruct"
    logger.info(f"cal_replicate Starting. Prompt preview: {prompt.strip()[:100]}...")
    start = time.time()
    REPLICATE_CALL_TOTAL.labels(model_name=model_name).inc()
    try:
        result = replicate.run(model_name,input={"prompt": prompt ,"temperature": 0.0 ,"max_tokens": max_tokens , "system_prompt": system_prompt})
        logger.info(f"successful call_replicate")
        duration = time.time() - start
        REPLICATE_CALL_TIME.labels(model_name=model_name).observe(duration)
    except ReplicateError as e:
        duration = time.time() - start
        logger.error(f"[Replicate] ReplicateError: {e} | Detail: {getattr(e, 'detail', 'No detail')}")
        REPLICATE_CALL_FAILURES.labels(model_name=model_name, error_type="replicate_error").inc()
        REPLICATE_CALL_TIME.labels(model_name=model_name).observe(duration)
        return "500"

    except requests.exceptions.RequestException as e:
        duration = time.time() - start
        logger.error(f"[Replicate] Network error: {e}")
        REPLICATE_CALL_FAILURES.labels(model_name=model_name, error_type="[Replicate] Unexpected error:{e}").inc()
        REPLICATE_CALL_TIME.labels(model_name=model_name).observe(duration)
        return "500"

    except Exception as e:
        duration = time.time() - start
        logger.exception(f"[Replicate] Unexpected error: {e}")
        REPLICATE_CALL_FAILURES.labels(model_name=model_name, error_type="unknown").inc()
        REPLICATE_CALL_TIME.labels(model_name=model_name).observe(duration)
        return "500"
  
    
    duration = time.time() - start
    REPLICATE_CALL_TIME.labels(model_name=model_name).observe(duration)
    result_str = ''.join(result)
    response_text = result_str
    logger.info(f"End of cal_manual_first_replicate func")
    return response_text


