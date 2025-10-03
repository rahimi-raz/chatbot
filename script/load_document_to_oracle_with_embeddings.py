"""
Script: load_document_to_oracle_with_embeddings.py

Description:
    This script processes a CSV/Excel file containing textual data, generates vector embeddings for each text entry
    using a SentenceTransformer model, and stores both the original texts and their embeddings into an Oracle database.
    It allows partial control over chunk naming through configuration patterns.

Usage:
   <in docker or your python environment:>
    cd chatbot-backend/ 
    python script/load_document_to_oracle_with_embeddings.py --config config/write_data_config.ini

    If the `--config` flag is not provided, the script defaults to 'config.ini'.

Configuration INI must include:
    [database]
    db_dsn = your_db_dsn
    db_username = your_username
    db_password = your_password

    [paths]
    doc_data_path = path/to/your/text_data.csv
    hf_home = path/to/huggingface/cache

    [settings]
    business_id = your_business_id
    model_name = Snowflake/snowflake-arctic-embed-l-v2.0

    [rag_patterns] (Optional)
    rag_text_1 = 1-5
    rag_text_2 = 1-4
    ...

Requirements:
    - cx_Oracle
    - SQLAlchemy
    - pandas
    - numpy
    - sentence-transformers
"""

import os
import numpy as np
import pandas as pd
from datetime import datetime
import struct
import configparser
import argparse

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError


# Initialize declarative base
Base = declarative_base()

# --- Database Models ---
class PromptRecord(Base):
    __tablename__ = 'prompt'
    id = Column(Integer, primary_key=True, autoincrement=True)
    flag_call = Column(String(50))
    business_id = Column(String(20))
    prompt_text = Column('prompt_text', Text) # For Oracle, Text usually maps to CLOB
    c_date = Column(DateTime)
    u_date = Column(DateTime)

class EmbeddingRecord(Base):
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

# --- Helper Functions ---
def get_db_engine(config):
    """Creates and returns  SQLAlchemy engine from config settings."""
    db_dsn = config['database']['db_dsn']
    db_username = config['database']['db_username']
    db_password = config['database']['db_password']
    return create_engine(f"oracle+cx_oracle://{db_username}:{db_password}@{db_dsn}")

def load_doc(doc_data_path, rag_patterns_config):
    """
    Loads and preprocesses the document data from a CSV or Excel file,
    generating chunks based on config patterns or fallback naming (rag_text_X).

    Parameters:
    - doc_data_path (str): Path to the input document file (.csv or .xlsx).
    - rag_patterns_config (dict): RAG pattern definitions from the config file.

    Returns:
    - pd.DataFrame: A dataframe with 'prompt' and 'chunk' columns.
    """
    # Determine file type by extension and load accordingly
    file_ext = os.path.splitext(doc_data_path)[1].lower()
    if file_ext == '.csv':
        doc_df = pd.read_csv(doc_data_path, header=None)
    elif file_ext in ['.xls', '.xlsx']:
        doc_df = pd.read_excel(doc_data_path, header=None)
    else:
        raise ValueError(f"Unsupported file format: {file_ext}. Only .csv and .xlsx are supported.")

    
    # Try to generate chunks from config
    predefined_rag_list = []
    
    # Check if the rag_patterns section exists and has content
    if rag_patterns_config and len(rag_patterns_config) > 0:
        print("Generating RAG chunks from config patterns.")
        for key, value in rag_patterns_config.items():
            try:
                # Expecting format like 'start-end'
                start, end = map(int, value.split('-'))
                for i in range(start, end + 1):
                    # Replace underscore with dot for the key, then add _i
                    # e.g., 'rag_text_1' -> 'rag_text.1' -> 'rag_text_1_i'
                    # No, actually keep the underscore. `key` is already `rag_text_1`
                    predefined_rag_list.append(f"{key}_{i}")
            except ValueError:
                print(f"Warning: Invalid range format for {key}: {value}. Skipping this pattern.")
        
        # Sort to ensure consistent ordering if new patterns are added
        predefined_rag_list.sort(key=lambda x: [int(s) if s.isdigit() else s for s in x.replace('rag_text_', '').replace('_', '.').split('.')])
    else:
        print("No RAG patterns found in config. Generating simple 'rag_text_X' chunks.")

    n_data = len(doc_df)
    n_predefined = len(predefined_rag_list)

    if n_predefined > n_data:
        raise ValueError(
            f"Number of predefined RAG chunks ({n_predefined}) exceeds the number of data rows ({n_data}). "
            "Please adjust your config or data."
        )

    # Combine predefined with dynamically generated chunks for the remaining data
    if n_predefined > 0:
        remaining_chunks_count = n_data - n_predefined
        if remaining_chunks_count > 0:
            # Find the largest existing rag_text_X base
            last_predefined_chunk = predefined_rag_list[-1] if predefined_rag_list else "rag_text_1_1"
            try:
                # Extract the base number (e.g., 12 from rag_text_12_16)
                last_base_number = int(last_predefined_chunk.split('_')[-2])
            except (IndexError, ValueError):
                last_base_number = 0 # Fallback if parsing fails

            dynamic_start_index = 1 # Always start dynamic from 1 if a new group
            # If the last base number was e.g., 12, start new dynamic group as 13
            next_base_number = last_base_number + 1

            dynamic_rag_texts = [f"rag_text_{next_base_number}_{i}" for i in range(dynamic_start_index, remaining_chunks_count + dynamic_start_index)]
            doc_df['chunk'] = predefined_rag_list + dynamic_rag_texts
        else:
            doc_df['chunk'] = predefined_rag_list
    else: # Fallback: No rag_patterns in config or empty
        doc_df['chunk'] = [f"rag_text_{i+1}" for i in range(n_data)]
    print(doc_df['chunk'].tolist())

    doc_df = doc_df.iloc[:, 0].to_frame().join(doc_df['chunk'])
    doc_df = doc_df.rename(columns={doc_df.columns[0]: 'prompt'})
    # doc_df = doc_df.iloc[:, 0].to_frame().rename(columns={doc_df.columns[0]: 'prompt'})
    return doc_df

def delete_embedding_records(engine, business_id, chunk_prefix):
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

def delete_prompt_records(engine, business_id, flag_call_prefix):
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

def insert_records(engine, records, record_type_name):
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

# --- Main Script Execution ---
if __name__ == "__main__":
    # Setup Argument Parser
    parser = argparse.ArgumentParser(description="Process document data and generate embeddings for a chatbot.")
    parser.add_argument(
        '-c', '--config',
        type=str,
        default='config.ini', # Default config file name
        help='Path to the configuration INI file (e.g., config.ini or /path/to/my_config.ini)'
    )
    args = parser.parse_args()
    
    # Load configuration
    config = configparser.ConfigParser()
    config_path = args.config
    
    if not os.path.exists(config_path):
        print(f"Error: Configuration file not found at '{config_path}'")
        exit(1) # Exit if config file doesn't exist
    try:
        config.read(config_path)
    except configparser.Error as e:
        print(f"Error reading config file '{config_path}': {e}")
        exit(1)
    
    # Set HF_HOME environment variable
    os.environ['HF_HOME'] = config['paths']['hf_home']
    from sentence_transformers import SentenceTransformer

    # Get parameters from config
    business_id = config['settings']['business_id']
    doc_data_path = config['paths']['doc_data_path']
    model_name = config['settings']['model_name']
    # Get rag patterns from config, or an empty dict if section not found
    rag_patterns_config = config['rag_patterns'] if 'rag_patterns' in config else {}

    # 1. Database Connection and Table Creation
    engine = get_db_engine(config)
    Base.metadata.create_all(engine)

    # 2. Load and Preprocess Document Data
    doc_df = load_doc(doc_data_path, rag_patterns_config)
    print(f"Loaded {len(doc_df)} documents.")

    # 3. Delete existing Prompt records
    delete_prompt_records(engine, business_id, flag_call_prefix="rag_text")

    # 4. Prepare and Insert new Prompt records
    prompt_records = []
    for _, row in doc_df.iterrows():
        prompt_records.append(
            PromptRecord(
                flag_call=row['chunk'],
                prompt_text=row['prompt'],
                business_id=business_id,
                c_date=datetime.now(),
                u_date=datetime.now()
            )
        )
    insert_records(engine, prompt_records, "Prompt")

    # 5. Generate Embeddings
    print(f"Loading Sentence Transformer model: {model_name}")
    model = SentenceTransformer(model_name)
    print(f"Generating embeddings...")
    document_embeddings = model.encode(doc_df['prompt'].tolist())
    print(f"Generated embeddings for {len(document_embeddings)} documents.")

    # 6. Delete existing Embedding records
    delete_embedding_records(engine, business_id, chunk_prefix="rag_tex")

    # 7. Prepare and Insert new Embedding records
    embedding_records = []
    for embedding, chunk in zip(document_embeddings, doc_df['chunk']):
        embedding_records.append(
            EmbeddingRecord(
                chunk=chunk,
                vector=embedding,
                business_id=business_id,
                c_date=datetime.now(),
                u_date=datetime.now()
            )
        )
    insert_records(engine, embedding_records, "Embedding")

    print("\n✅Script finished successfully.")