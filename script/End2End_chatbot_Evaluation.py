# !pip install tensorflow tensorflow-hub bert-score
# python script/End2End_chatbot_Evaluation.py --config config/end2end-eval-config.ini
import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
import sys
# Uncomment if error
def suppress_stderr():
    # Redirect file descriptor 2 (stderr) to /dev/null
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 2)  # 2 is the file descriptor for stderr
suppress_stderr()
import pandas as pd
import numpy as np
import configparser
from sklearn.metrics.pairwise import cosine_similarity
from bert_score import score
import tensorflow_hub as hub
import tensorflow as tf
os.environ['HF_HOME'] = "/usr/src/app/HDD/Embedding Stuff/Models"
from sentence_transformers import SentenceTransformer, util, CrossEncoder
import argparse

def load_config(config_file='config.ini'):
    """Loads configuration from the specified INI file."""
    config = configparser.ConfigParser()
    config.read(config_file)
    return config

def load_and_prepare_data(data_path, sheet_name):
    """
    Loads data from an Excel file, renames columns, and handles missing data.
    """
    df = pd.read_excel(data_path, sheet_name=sheet_name)

    # Assign 'Answer' to 'correct answer' where 'Status' is True
    df.loc[df['Status'] == True, 'correct answer'] = df['Answer']

    # Drop the 'Status' column
    df = df.drop(columns=['Status'])

    # Rename the remaining columns
    df = df.rename(columns={
        'Question': 'Question',
        'Answer': 'Chatbot Answer',
        'correct answer': 'Correct Answer'
    })

    # Find and report rows with NaNs before dropping
    nan_rows = df[df.isnull().any(axis=1)]
    for idx, row in nan_rows.iterrows():
        missing_cols = row[row.isnull()].index.tolist()
        print(f"Row {idx} dropped due to missing data in: {', '.join(missing_cols)}")

    # Drop rows with any NaN values and reset index
    df = df.dropna().reset_index(drop=True)
    return df
    
def calculate_cosine_similarity_metric(df, model_name, threshold):
    """
    Calculates Cosine Similarity using SentenceTransformer embeddings.
    """
    # from sentence_transformers import SentenceTransformer, util, CrossEncoder
    print(f"\n--- Calculating Cosine Similarity with model: {model_name} ---")
    model = SentenceTransformer(model_name)
    df['Chatbot Answer Embedding'] = df['Chatbot Answer'].apply(lambda x: model.encode(x))
    df['Correct Answer Embedding'] = df['Correct Answer'].apply(lambda x: model.encode(x))

    df['Snowflake Similarity'] = df.apply(
        lambda row: cosine_similarity(
            [row['Chatbot Answer Embedding']],
            [row['Correct Answer Embedding']]
        )[0][0], axis=1
    )
    df = df.drop(columns=['Chatbot Answer Embedding', 'Correct Answer Embedding'])

    low_similarity_df = df[df['Snowflake Similarity'] < threshold]
    print(f"Rows with Cosine Similarity below {threshold}:\n{low_similarity_df[['Question', 'Chatbot Answer', 'Correct Answer', 'Snowflake Similarity']]}")
    return df

def calculate_bertscore_metric(df, threshold):
    """
    Calculates BERTScore (Precision, Recall, F1).
    """
    print("\n--- Calculating BERTScore ---")
    P, R, F1 = score(df['Chatbot Answer'].tolist(), df['Correct Answer'].tolist(), lang='en', verbose=True)
    df['BERTScore_F1'] = F1.numpy()

    low_score_df = df[df['BERTScore_F1'] < threshold]
    print(f"Rows with BERTScore F1 below {threshold}:\n{low_score_df[['Question', 'Chatbot Answer', 'Correct Answer','BERTScore_F1']]}")
    return df

def calculate_cross_encoder_metric(df, model_name, threshold):
    """
    Calculates similarity using a CrossEncoder model.
    """
    print(f"\n--- Calculating CrossEncoder Similarity with model: {model_name} ---")
    model = CrossEncoder(model_name)
    sentence_pairs = list(zip(df["Chatbot Answer"], df["Correct Answer"]))
    df["CrossEncoder_Similarity"] = model.predict(sentence_pairs)

    low_similarity_df = df[df['CrossEncoder_Similarity'] < threshold]
    print(f"Rows with CrossEncoder Similarity below {threshold}:\n{low_similarity_df[['Question', 'Chatbot Answer', 'Correct Answer','CrossEncoder_Similarity']]}")
    return df

def calculate_sbert_metric(df, model_name, threshold):
    """
    Calculates similarity using an SBERT model.
    """
    print(f"\n--- Calculating SBERT Similarity with model: {model_name} ---")
    sbert_model = SentenceTransformer(model_name)
    sbert_chatbot_embeddings = sbert_model.encode(df['Chatbot Answer'].tolist(), convert_to_tensor=True)
    sbert_correct_embeddings = sbert_model.encode(df['Correct Answer'].tolist(), convert_to_tensor=True)
    sbert_sim_scores = util.cos_sim(sbert_chatbot_embeddings, sbert_correct_embeddings).diagonal()
    df['SBERT_Similarity'] = sbert_sim_scores.cpu().numpy()

    low_similarity_df = df[df['SBERT_Similarity'] < threshold]
    print(f"Rows with SBERT Similarity below {threshold}:\n{low_similarity_df[['Question', 'Chatbot Answer', 'Correct Answer', 'SBERT_Similarity']]}")
    return df

def calculate_simcse_metric(df, model_name, threshold):
    """
    Calculates similarity using a SimCSE model.
    """
    print(f"\n--- Calculating SimCSE Similarity with model: {model_name} ---")
    simcse_model = SentenceTransformer(model_name)
    simcse_chatbot_embeddings = simcse_model.encode(df['Chatbot Answer'].tolist(), convert_to_tensor=True)
    simcse_correct_embeddings = simcse_model.encode(df['Correct Answer'].tolist(), convert_to_tensor=True)
    simcse_sim_scores = util.cos_sim(simcse_chatbot_embeddings, simcse_correct_embeddings).diagonal()
    df['SimCSE_Similarity'] = simcse_sim_scores.cpu().numpy()

    low_similarity_df = df[df['SimCSE_Similarity'] < threshold]
    print(f"Rows with SimCSE Similarity below {threshold}:\n{low_similarity_df[['Question', 'Chatbot Answer', 'Correct Answer', 'SimCSE_Similarity']]}")
    return df

def calculate_use_metric(df, model_url, threshold):
    """
    Calculates similarity using Universal Sentence Encoder (USE).
    """
    print(f"\n--- Calculating USE Similarity with model: {model_url} ---")
    use_model = hub.load(model_url)

    chatbot_embeddings = use_model(df['Chatbot Answer'].tolist())
    correct_embeddings = use_model(df['Correct Answer'].tolist())

    def cosine_similarity_np(a, b):
        return np.sum(a * b, axis=1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1))

    similarity_scores = cosine_similarity_np(chatbot_embeddings.numpy(), correct_embeddings.numpy())
    df['USE_Similarity'] = similarity_scores

    low_similarity_df = df[df['USE_Similarity'] < threshold]
    print(f"Rows with USE Similarity below {threshold}:\n{low_similarity_df[['Question', 'Chatbot Answer', 'Correct Answer', 'USE_Similarity']]}")
    return df

def write_results(df, output_dir):
    """
    Writes the full DataFrame, overall metrics, and aggregate statistics
    to a text file and console.
    """
    os.makedirs(output_dir, exist_ok=True)
    output_filepath = os.path.join(output_dir, 'evaluation_results.txt')
    df.to_csv(os.path.join(output_dir, 'evaluation_df.csv'), index=False)

    # Identify columns that are metrics (similarity or score based)
    metric_cols = [col for col in df.columns if any(s in col for s in ['Similarity', 'BERTScore'])]
    
    with open(output_filepath, 'w') as f:

        f.write("--- Aggregate Statistics for Each Metric ---\n")
        print("\n--- Aggregate Statistics for Each Metric ---")
        for col in metric_cols:
            if col in df.columns:
                mean_val = df[col].mean()
                std_val = df[col].std()
                min_val = df[col].min()
                max_val = df[col].max()
                median_val = df[col].median()

                f.write(f"{col}:\n")
                f.write(f"  Mean: {mean_val:.4f}\n")
                f.write(f"  Standard Deviation: {std_val:.4f}\n")
                f.write(f"  Min: {min_val:.4f}\n")
                f.write(f"  Max: {max_val:.4f}\n")
                f.write(f"  Median: {median_val:.4f}\n")
                f.write("\n")

                print(f"{col}:")
                print(f"  Mean: {mean_val:.4f}")
                print(f"  Standard Deviation: {std_val:.4f}")
                print(f"  Min: {min_val:.4f}")
                print(f"  Max: {max_val:.4f}")
                print(f"  Median: {median_val:.4f}")
                print() # Empty line for readability
        f.write("\n")
    print(f"\nResults saved to: {output_filepath}")
    
def main(config):
    """Main function to run the chatbot evaluation script."""
    print("Starting...")
    data_path = config.get('PATHS', 'data_path')
    output_dir = config.get('PATHS', 'output_dir')
    sheet_name = config.get('PATHS', 'sheet_name')

    df = load_and_prepare_data(data_path, sheet_name)

    # Calculate metrics based on config
    if config.getboolean('METRICS', 'calculate_cosine_similarity'):
        model_name = config.get('MODELS', 'sentence_transformer_model')
        threshold = config.getfloat('THRESHOLDS', 'cosine_similarity_threshold', fallback=0.8)
        df = calculate_cosine_similarity_metric(df.copy(), model_name, threshold)

    if config.getboolean('METRICS', 'calculate_bertscore'):
        threshold = config.getfloat('THRESHOLDS', 'bertscore_f1_threshold')
        df = calculate_bertscore_metric(df.copy(), threshold)

    if config.getboolean('METRICS', 'calculate_cross_encoder'):
        model_name = config.get('MODELS', 'cross_encoder_model')
        threshold = config.getfloat('THRESHOLDS', 'cross_encoder_threshold',  fallback=0.8)
        df = calculate_cross_encoder_metric(df.copy(), model_name, threshold)

    if config.getboolean('METRICS', 'calculate_sbert'):
        model_name = config.get('MODELS', 'sbert_model')
        threshold = config.getfloat('THRESHOLDS', 'sbert_threshold',  fallback=0.8)
        df = calculate_sbert_metric(df.copy(), model_name, threshold)

    if config.getboolean('METRICS', 'calculate_simcse'):
        model_name = config.get('MODELS', 'simcse_model')
        threshold = config.getfloat('THRESHOLDS', 'simcse_threshold',  fallback=0.8)
        df = calculate_simcse_metric(df.copy(), model_name, threshold)

    if config.getboolean('METRICS', 'calculate_use'):
        model_url = config.get('MODELS', 'use_model_url')
        threshold = config.getfloat('THRESHOLDS', 'use_threshold',  fallback=0.8)
        df = calculate_use_metric(df.copy(), model_url, threshold)

    write_results(df, output_dir)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process document data and generate embeddings for a chatbot.")
    parser.add_argument(
        '-c', '--config',
        type=str,
        default='config.ini', # Default config file name
        help='Path to the configuration INI file (e.g., config.ini or /path/to/my_config.ini)'
    )
    args = parser.parse_args()
    config_path = args.config
    config = load_config(config_path)
    main(config)