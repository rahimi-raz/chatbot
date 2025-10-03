import requests
import time
from datetime import datetime
import uuid

# Config
API_URL = 'https://chatbotai-stage.efarda.ir/api/question_flash'
AUTH_TOKEN = '7b9a7b48c04c908a6e347aa07fd4ae4b'
USER_IP = '192.168.112.228'
BUSINESS_ID = 'abank_v2'
USER_ID = f'uid_{USER_IP}'
BUSINESS_NAME = 'abank_v2'

# Your 6 questions
questions = [
    "اسمت چیه؟",
    "چطور می‌تونم حساب باز کنم؟",
    "کد پیگیری کجاست؟",
    "چطور رمز عابربانک رو عوض کنم؟",
    "نسخه اندروید آبانک رو از کجا دانلود کنم؟",
    "استعلام شماره شبا رو از کجا بگیرم؟"
]

def generate_conversation_id():
    return f"dev_test_{uuid.uuid4().hex[:6]}"

def send_question(conversation_id, question):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    payload = {
        "question": question,
        "user_IP": USER_IP,
        "conversation_id": conversation_id,
        "business_id": BUSINESS_ID,
        "user_id": USER_ID,
        "request_timestamp": timestamp,
        "business_name": BUSINESS_NAME
    }

    headers = {
        "Authorization": f"Bearer {AUTH_TOKEN}",
        "Content-Type": "application/json",

    }

    try:
        response = requests.post(API_URL, headers=headers, json=payload)
        print(f"[{timestamp}] Sent: {question}")
        print(f"Status: {response.status_code} - {response.text[:100]}")
    except Exception as e:
        print(f"Error: {e}")

def run_loop():
    print("Script started...")
    while True:
        conversation_id = generate_conversation_id()
        print(f"--- Starting new conversation: {conversation_id} ---")
        for q in questions:
            send_question(conversation_id, q)
            time.sleep(5 * 60)  # Wait 5 minutes before next question

if __name__ == "__main__":
    print("Main started")
    try:
        run_loop()
    except Exception as e:
        logging.exception("Fatal error in main loop")

