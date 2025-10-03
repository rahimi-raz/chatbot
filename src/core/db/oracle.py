import os
import time
import struct
import platform
import cx_Oracle
import numpy as np
from sqlalchemy import  create_engine, event, Column, Integer, String, CLOB, TIMESTAMP, text, Text, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from src.logger import logger  
from src.metrics import PERF_TIMINGS



# Initialize Oracle client (specific to your setup)
if  platform.platform().split('-')[0] == 'Windows':
    cx_Oracle.init_oracle_client(lib_dir=r"C:\oracle\instantclient-basic-windows.x64-23.4.0.24.05\instantclient_23_4")


Base = declarative_base()

class Prompt(Base):
    __tablename__ = 'prompt'
    id = Column(Integer, primary_key=True, autoincrement=True)
    business_id = Column(String(20))
    flag_call = Column(String(22))
    prompt_text = Column(CLOB)
    c_date = Column(TIMESTAMP)
    u_date = Column(TIMESTAMP)

class Chb_user(Base):
    __tablename__ = 'chb_user'
    id = Column(Integer, primary_key=True, autoincrement=True)
    business_name = Column(String(255))
    role_id = Column(String)
    api_key = Column(String)
    replicate_token = Column(String)
    c_date = Column(TIMESTAMP)
    u_date = Column(TIMESTAMP)

class Embeddings(Base):
    __tablename__ = 'embeddings'
    id = Column(Integer, primary_key=True)
    chunk = Column(String(50))
    _vector = Column('vector', Text) # For Oracle, Text usually maps to CLOB
    business_id = Column(String(20))
    c_date = Column(DateTime)
    u_date = Column(DateTime)

    @property
    def vector(self):
        """Convert CLOB (stored as hex string) back to float list."""
        if self._vector is None:
            return None
        byte_data = bytes.fromhex(self._vector)
        # Assuming the vector always has 1024 float elements
        return list(struct.unpack('1024f', byte_data))

    @vector.setter
    def vector(self, value):
        """Validate and convert float list to CLOB (hex string for storage)."""
        if not isinstance(value, (list, np.ndarray)) or len(value) != 1024:
            raise ValueError("Vector must be a list or numpy array containing exactly 1024 float elements")
        self._vector = struct.pack('1024f', *value).hex()

class Request(Base):
    __tablename__ = 'request'
    id = Column(Integer, primary_key=True, autoincrement=True)
    question = Column(CLOB)
    ip = Column(String(45))
    id_conversation = Column(String)
    id_business = Column(String(22))
    request_datetime = Column(TIMESTAMP)
    request_timestamp = Column(TIMESTAMP)
    user_id = Column(String(50))
    raw_request = Column(CLOB)

class Response(Base):
    __tablename__ = 'response'
    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(Integer)
    first_call_answer = Column(CLOB)
    first_call_datetime = Column(TIMESTAMP)
    second_call_datetime = Column(TIMESTAMP)
    second_call_answer = Column(CLOB)
    relative_flag = Column(String(1))

class Feedback(Base):
    __tablename__ = 'feedback'
    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(Integer)
    feedback = Column(CLOB)
    is_correct = Column(String(5))
    id_conversation = Column(String)
    id_business = Column(String(22))

# Database connection
DB_USERNAME = os.environ['DB_USERNAME']
DB_PASSWORD = os.environ['DB_PASSWORD']
DB_DSN = os.environ['DB_DSN']

engine = create_engine(f"oracle+cx_oracle://{DB_USERNAME}:{DB_PASSWORD}@{DB_DSN}")
Session = sessionmaker(bind=engine)
session = Session()


def insert_request_to_db(question, user_IP, conversation_id, business_id, request_datetime, request_timestamp, user_id="", raw_request=""):
    """Insert a request into the request table."""
    logger.info("Inserting request to the database.")

    with Session() as session:
        try:
            new_request = Request(
                question=question,
                ip=user_IP,
                id_conversation=conversation_id,
                id_business=business_id,
                request_datetime=request_datetime,
                request_timestamp=request_timestamp,
                user_id=user_id,
                raw_request=raw_request
            )
            session.add(new_request)
            session.commit()
            logger.info(f"Inserted request with ID: {new_request.id}")
            return new_request.id
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error inserting request to DB for request ID {conversation_id}: {e}")
            raise
    

def insert_response_to_db(request_id, final_prompt, response1_time, response2_time, answer2, relative_flag):
    """Insert a response into the response table."""
    logger.info("Inserting response to the database.")
    
    # Use a context manager to handle the session
    with Session() as session:
        try:
            new_response = Response(
                request_id=request_id,
                first_call_answer=final_prompt,
                first_call_datetime=response1_time,
                second_call_datetime=response2_time,
                second_call_answer=answer2,
                relative_flag=relative_flag
            )
            session.add(new_response)
            session.commit()
            logger.info(f"Inserted response for request ID: {request_id}")
        except SQLAlchemyError as e:
            session.rollback()  # Rollback the session in case of error
            logger.error(f"Error inserting response to DB for request ID {request_id}: {e}")
            raise
    

def insert_feedback_to_db(request_id,feedback,is_correct,conversation_id,business_id):
    """Insert a FEEDBACK into the feedback table."""
    logger.info("Inserting FEEDBACK to the database.")
    
    # Use a context manager to handle the session
    with Session() as session:
        try:
            new_response = Feedback(
                request_id=request_id,
                feedback=feedback,
                is_correct=is_correct,
                id_conversation=conversation_id,
                id_business=business_id
            )
            session.add(new_response)
            session.commit()
            logger.info(f"Inserted FEEDBACK for request ID: {request_id}")
        except SQLAlchemyError as e:
            session.rollback()  # Rollback the session in case of error
            logger.error(f"Error inserting FEEDBACK to DB for request ID {request_id}: {e}")
            raise

@event.listens_for(engine, "before_cursor_execute")
def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    conn.info.setdefault("query_start_time", []).append(time.time())

@event.listens_for(engine, "after_cursor_execute")
def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    start_time = conn.info["query_start_time"].pop()
    duration = time.time() - start_time
    # DB_QUERY_TIME.labels(query_type="select").observe(duration)  # Adjust label dynamically
    PERF_TIMINGS.labels(operation="db_query").observe(duration)

def delete_embedding_records(business_id, chunk_prefix):
    """Deletes embeddings that match business_id and chunk prefix."""
    
    table_name = "embeddings"
    query = text(f"""
        DELETE FROM {table_name}
        WHERE business_id = :business_id
        AND chunk LIKE :prefix
    """)
    params = {
        "business_id": business_id,
        "prefix": f"{chunk_prefix}%"
    }

    try:
        with engine.connect() as connection:
            result = connection.execute(query, params)
            connection.commit()
            print(f"Deleted rows from '{table_name}' where chunk LIKE '{chunk_prefix}%' and business_id = '{business_id}'")
    except SQLAlchemyError as e:
        print(f"An error occurred while deleting from '{table_name}': {e}")

def delete_prompt_records(business_id, flag_call_prefix):
    """Deletes prompts that match business_id and flag_call prefix."""
    
    table_name = "prompt" 
    query = text(f"""
        DELETE FROM {table_name}
        WHERE business_id = :business_id
        AND flag_call LIKE :prefix
    """)
    params = {
        "business_id": business_id,
        "prefix": f"{flag_call_prefix}%"
    }

    try:
        with engine.connect() as connection:
            result = connection.execute(query, params)
            connection.commit()
            print(f"Deleted rows from '{table_name}' where flag_call LIKE '{flag_call_prefix}%' and business_id = '{business_id}'")
    except SQLAlchemyError as e:
        print(f"An error occurred while deleting from '{table_name}': {e}")

def insert_records(records, record_type_name):
    """Inserts a list of records into the database."""
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        session.bulk_save_objects(records)
        session.commit()
        print(f"Inserted {len(records)} {record_type_name} records successfully")
    except Exception as e:
        session.rollback()
        print(f"Error inserting {record_type_name} records: {e}")
    finally:
        session.close()
