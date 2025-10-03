import json
import jdatetime
import replicate
from datetime import timedelta,datetime
from flask import Flask, request, make_response, Blueprint

from src.auth import token_required
from src.core.db.redis import read_prompt_from_redis
from src.logger import logger

router = Blueprint('entity', __name__)
#####################################################################
###                         entity                                ### 
#####################################################################
def generate_entity_extraction_text(template,question,income_expense):
    days_of_week = {  
        0: "شنبه",  
        1: "یکشنبه",  
        2: "دوشنبه",  
        3: "سه‌شنبه",  
        4: "چهارشنبه",  
        5: "پنج‌شنبه",  
        6: "جمعه"  }  
    replace_dict = {}
    shamsi_date = jdatetime.datetime.now() 
    day_index = shamsi_date.weekday()  
    replace_dict['SSS_DAY_'] = days_of_week[day_index] 
    replace_dict['SSS_DATE_1_'] = shamsi_date.strftime('%Y/%m/%d %H:%M:%S') 
    replace_dict['SSS_DATE_13_'] = shamsi_date.strftime('%Y/%m/%d') 
    replace_dict['SSS_DATE_14_'] = (shamsi_date + timedelta(days=-1)).strftime('%Y/%m/%d') 
    replace_dict['SSS_DATE_15_'] = (shamsi_date + timedelta(days=-2)).strftime('%Y/%m/%d') 
    replace_dict['SSS_DATE_16_'] = (shamsi_date + timedelta(days=-3)).strftime('%Y/%m/%d') 
    replace_dict['SSS_DATE_2_'] = (shamsi_date + timedelta(days=-1)).strftime('%Y/%m/%d 12:30:00') 
    replace_dict['SSS_DATE_3_'] = (shamsi_date + timedelta(days=1)).strftime('%Y/%m/%d 05:00:00')
    replace_dict['SSS_DATE_4_'] = (shamsi_date + timedelta(days=-2)).strftime('%Y/%m/%d 00:00:00')
    replace_dict['SSS_DATE_5_'] = (shamsi_date + timedelta(days=-1)).strftime('%Y/%m/%d 09:00:00') 
    replace_dict['SSS_DATE_6_'] = (shamsi_date + timedelta(days=-2)).strftime('%Y/%m/%d 00:00:00')
    replace_dict['SSS_DATE_7_'] = (shamsi_date + timedelta(days=-1)).strftime('%Y/%m/%d 00:00:00')
    replace_dict['SSS_DATE_8_'] = (shamsi_date).strftime('%Y/%m/%d 00:00:00')
    replace_dict['SSS_DATE_9_'] = (shamsi_date).strftime('%Y/%m/%d 00:00:00')
    replace_dict['SSS_DATE_10_'] = (shamsi_date).strftime('%Y/%m/%d 00:00:00')
    replace_dict['SSS_DATE_11_'] = (shamsi_date + timedelta(hours=-2)).strftime('%Y/%m/%d %H:%M:%S')
    replace_dict['SSS_DATE_12_'] = (shamsi_date).strftime('%Y/%m/%d 00:00:00')
    replace_dict['SSS_INPUT_DATA_'] = question
    replace_dict['SSS_INPUT_CATEGORY_'] = income_expense

    output_text = template

    for var in replace_dict:
        output_text = output_text.replace(var,replace_dict[var])

    return output_text


@router.route('/api/entity', methods=['POST'],endpoint='entity')
@token_required
def api_entity_extraction():
    logger.info("Starting api_entity_extraction function.")
    data = request.json
    text = data.get('text')
    lst_cat_user = data.get('lst_cat')
    timestamp = data.get('date')

    # text = "فردا باید پنج تومن هدیه روز مادر بخرم. دیروز 1.5 میلیون هم قسط بانک سپه دادم. هفته دیگه صد ت.من وام میگیرم."
    business_id = "ent_pfm"

    p = read_prompt_from_redis(business_id,flag_call="rag_first_call")
    p = str(p['prompt_text'][0])
    income_expense = read_prompt_from_redis(business_id,flag_call="rag_income_expense")
    income_expense = str(income_expense['prompt_text'][0])
    logger.info(f"Income/Expense prompt: {income_expense} (type: {type(income_expense)})")

    template = generate_entity_extraction_text(p,text,income_expense)
     
    timestamp_train = datetime.strptime(timestamp, "%Y-%m-%d")

    prompt = template
    model = 'meta/meta-llama-3-70b-instruct'
    try:

        output = replicate.run(model, input = {"prompt": prompt, "temperature":0})
        output = ''.join(output)
        # logger.info(f"Model output before processing 1: {output}")
        output = output.strip()
        # logger.info(f"Model outoutput.stripput: {output}")
        result = output.replace("'",'')
        result = result.replace("{",'')
        result = result.replace("}",'')
        result = result.replace(",",'')
        result = result.split('\n')
        # logger.info(f"Model output before processing 2: {result} , {type(result)}")
    except Exception as e:
        logger.error(f"Error running model: {e}")
        return make_response(json.dumps({"error": "Model execution failed"}), 500)
        
    
    cnt_transaction = int([item for item in result if 'cnt_transaction' in item][0].split(':')[1].strip())
    logger.info(f"cnt_transaction: {cnt_transaction} , {type(cnt_transaction)}")

    res = {}
    res['cnt_transaction'] = cnt_transaction
    if cnt_transaction > 1:
        for i in range(1, cnt_transaction + 1):

            tmp = []
            for item in result:
                tmp_titel = item.strip().strip('\n')
                if tmp_titel.split(":")[0].endswith("_%s"%i):
                    tmp.append({item.rsplit("_", 1)[0].split(":")[0].strip(): item.split(":")[1].strip()})

            merged_dict = {k: v for d in tmp for k, v in d.items()}
            res['transaction_%i'%i] = merged_dict
    else:
        tmp = [item for item in result if 'cnt_transaction' not in item]
        res['transaction_1'] = {item.split(":")[0].strip(): item.split(":")[1].strip() for item in tmp if item.split(":")[0]}

    json_data = json.dumps(res, ensure_ascii=False)
    res = make_response(json_data)
    res.headers['Content-Type'] = 'application/json'
    
    origin = request.headers.get('Origin')

    if origin:
        res.headers['Access-Control-Allow-Origin'] = request.headers.get('Origin')
    else:
        res.headers['Access-Control-Allow-Origin'] = '*'
        
    res.headers['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE'
    res.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    res.headers['Access-Control-Allow-Credentials'] = 'true'
    logger.info(f"Model Final output after processing : {json_data}")
    return res
