import subprocess
import sys
import os
import glob
import json
import gzip
from tqdm import tqdm

# ================= CONFIGURATION =================
USER_DATA_ROOT = os.path.expanduser("~/timeline/data") 
DATASET = "entities"
MODEL_NAME = "meta-llama/Llama-2-13b-hf"
PORT = 8000

# Underscores are fine here; the script handles the conversion.
TARGET_SUBSET = [
    "Al_Gore", 
    "Bill_Clinton", 
    "Hamid_Karzai", 
    "Hu_Jintao", 
    "Charles_Taylor", 
    "Enron", 
    "Julian_Assange", 
    "Michelle_Obama", 
    "Silvio_Berlusconi", 
    "Steve_Jobs"
]

# Paths
CORPUS_DIR = "./corpus"
EXTRACTION_PATH = "./event_outputs"
TIMELINES_OUTPUT = "./timelines_output"
EVAL_OUTPUT = "./result/entities"
PYTHON_EXEC = sys.executable
# =================================================

def run_command(command, step_name):
    tqdm.write(f"\n{'='*60}")
    tqdm.write(f"STEP: {step_name}")
    tqdm.write(f"CMD: {' '.join(command)}")
    tqdm.write(f"{'='*60}\n")
    subprocess.run(command, check=True, text=True)

def aggregate_and_transform_articles():
    print(f"[*] Checking Aggregation status...")
    target_dir = os.path.join(CORPUS_DIR, DATASET)
    os.makedirs(target_dir, exist_ok=True)
    output_file = os.path.join(target_dir, "articles.jsonl")
    
    # === SKIP CHECK ===
    if os.path.exists(output_file) and os.path.getsize(output_file) > 0:
        print(f"[SKIP] Aggregation already done. Found: {output_file}")
        return
    # ==================
    
    print(f"[*] Aggregating and Transforming articles from {USER_DATA_ROOT}/{DATASET}...")
    source_path = os.path.join(USER_DATA_ROOT, DATASET)
    if not os.path.exists(source_path):
        print(f"[ERROR] Could not find folder: {source_path}")
        sys.exit(1)

    search_pattern = os.path.join(source_path, "*", "articles_preprocessed.jsonl*")
    found_files = glob.glob(search_pattern)
    
    if not found_files:
        print("[ERROR] No 'articles_preprocessed.jsonl' (or .gz) files found.")
        sys.exit(1)
    
    count = 0
    with open(output_file, 'w', encoding='utf-8') as outfile:
        for fname in tqdm(found_files, desc="Transforming Files", unit="file"):
            try:
                folder_name = os.path.basename(os.path.dirname(fname))
                inferred_keyword = folder_name.replace('_', ' ')
                
                if fname.endswith('.gz'):
                    infile = gzip.open(fname, 'rt', encoding='utf-8')
                else:
                    infile = open(fname, 'r', encoding='utf-8')
                
                with infile:
                    for line in infile:
                        try:
                            raw_data = json.loads(line)
                            if 'text' not in raw_data: continue
                            raw_time = raw_data.get('time', raw_data.get('date', ''))
                            if not raw_time: continue
                            
                            transformed_data = {
                                'keyword': inferred_keyword,
                                'title': raw_data.get('title', ''),
                                'date': raw_time[:10],
                                'content': raw_data['text'],
                                'index': raw_data.get('id', count)
                            }
                            outfile.write(json.dumps(transformed_data) + '\n')
                            count += 1
                        except json.JSONDecodeError: continue
            except Exception: continue
    print(f"[SUCCESS] Transformed and Merged {count} articles.")

def main():
    aggregate_and_transform_articles()
    subset_spaces = [x.replace('_', ' ') for x in TARGET_SUBSET]

    # 1. Event Generation
    print("[*] Starting Event Generation Phase...")
    
    # Calculate path where event files are saved to check for existence
    model_short_name = MODEL_NAME.split('/')[-1]
    event_save_dir = os.path.join(EXTRACTION_PATH, DATASET, model_short_name)

    if not subset_spaces:
        # If running ALL, we can't easily skip individual ones without loop. 
        # Assuming we are running subset as per config.
        cmd = [PYTHON_EXEC, "generate_events.py", "--dataset", DATASET, "--model", MODEL_NAME, "--extraction_path", EXTRACTION_PATH, "--port", str(PORT), "--corpus_path", CORPUS_DIR, "--ds_path", USER_DATA_ROOT]
        run_command(cmd, "Event Generation (All)")
    else:
        for kw in tqdm(subset_spaces, desc="Event Generation", unit="entity"):
            # === SKIP CHECK ===
            kw_underscore = kw.replace(' ', '_')
            expected_file = os.path.join(event_save_dir, f"{kw_underscore}_events.jsonl")
            
            if os.path.exists(expected_file) and os.path.getsize(expected_file) > 0:
                # Optional: Count lines to ensure it's not a partial crash?
                # For now, assuming existence means success.
                tqdm.write(f"[SKIP] Events already generated for: {kw}")
                continue
            # ==================

            cmd = [PYTHON_EXEC, "generate_events.py", "--dataset", DATASET, "--model", MODEL_NAME, "--extraction_path", EXTRACTION_PATH, "--port", str(PORT), "--corpus_path", CORPUS_DIR, "--ds_path", USER_DATA_ROOT, "--keyword", kw]
            run_command(cmd, f"Event Generation ({kw})")

    # 2. Incremental Clustering
    input_event_path = os.path.join(EXTRACTION_PATH, DATASET, MODEL_NAME.split('/')[-1])
    
    if not subset_spaces:
         cmd = [PYTHON_EXEC, "generate_clusters.py", "--model", MODEL_NAME, "--output", TIMELINES_OUTPUT, "--input", input_event_path, "--top_n", "20", "--dataset", DATASET, "--incremental", "--port", str(PORT), "--ds_path", USER_DATA_ROOT, "--keyword", "all"]
         run_command(cmd, "Clustering (All)")
    else:
        print(f"[*] Starting Clustering Phase...")
        for kw in tqdm(subset_spaces, desc="Clustering", unit="entity"):
            # Note: We don't skip clustering as easily because output is a folder structure 
            # and it crashed here last time. We re-run to be safe.
            cmd = [
                PYTHON_EXEC, "generate_clusters.py",
                "--model", MODEL_NAME,
                "--output", TIMELINES_OUTPUT,
                "--input", input_event_path,
                "--top_n", "20",
                "--dataset", DATASET,
                "--incremental",
                "--port", str(PORT),
                "--ds_path", USER_DATA_ROOT,
                "--keyword", kw
            ]
            run_command(cmd, f"Clustering ({kw})")

    # 3. Evaluation
    timelines_path_full = os.path.join(TIMELINES_OUTPUT, DATASET, MODEL_NAME.split('/')[-1])
    cmd_eval = [
        PYTHON_EXEC, "cluster_tls_eval.py",
        "--timelines_path", timelines_path_full,
        "--events_path", input_event_path,
        "--output", EVAL_OUTPUT,
        "--dataset", DATASET,
        "--text_rank",
        "--ds_path", USER_DATA_ROOT
    ]
    if subset_spaces:
        cmd_eval.append("--keyword")
        cmd_eval.extend(subset_spaces)

    run_command(cmd_eval, "Timeline Evaluation")

if __name__ == "__main__":
    main()