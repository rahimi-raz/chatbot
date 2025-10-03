import json
import requests
from src.logger import logger
from flask import request, jsonify, abort, Blueprint
import time

router = Blueprint('voice', __name__)
#####################################################################
###                      voicectext                               ### 
#####################################################################

@router.route('/api/voicectext', methods=['POST'],endpoint='voice2text')
def process_voice():
    logger.info("Starting voicectext Func")
    #data = request.json
    try:
        try:
            voice = request.files['voice']
            name = request.form.get('name')
            auth = request.form.get('auth')

            url_user_login = 'https://apis.hara.co.ir/speech/user/login'
            payload = {"username": "admin1", "password":"!@#$%^"}
            token = json.loads(requests.post(url_user_login,json=payload).text)['token']

            if not voice or not token or not name:
                return jsonify({'Error': 'Not Data Found'}), 553
        
        except Exception as e:
            logger.exception("HARA error : %s", e)
            jsonify({'Error': str(e)}), 554
        
        if auth == 'lkda4fe0a35ba163bfad58ea6e6e57yu':
            try:
                url_speech_2_text = "https://apis.hara.co.ir/speech/speech/insert?phoneNumber=1234567890"
                headers = {"accept": "*/*", "Authorization": "Bearer %s"%token}
                files = {"file": (name, voice , "audio/mpeg"),}
                response = requests.post(url_speech_2_text, headers=headers, files=files)
                call_id = json.loads(response.text)['callId']
                url_text = "https://apis.hara.co.ir/speech/speech/%s"%call_id
            except Exception as e:
                logger.exception("HARA2 error : %s", e)
                return jsonify({"Error": str(e)}), 555
            
            try:
                while True:

                    response = requests.get(url_text, headers=headers)
                    text = json.loads(response.text)['text']
                    if len(text) > 0:
                        break

                    else:
                        time.sleep(0.3)
            
                res = {'voice2text': text}
                json_data = json.dumps(res, ensure_ascii=False)
                return json_data, 200

            except Exception as e:
                logger.exception("Error in convert voice to text to hara: %s", e)
                return jsonify({"Error": str(e)}), 556
        
        else:
            logger.info("Error in convert voice to text to hara")
            abort(403)
    except Exception as e:
            logger.exception("Error in convert voice to text to hara: %s", e)
            return jsonify({"Error": str(e)}), 570


