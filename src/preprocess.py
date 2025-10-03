import os
import pandas as pd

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