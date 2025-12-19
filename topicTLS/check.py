import glob
import json
import os

# Adjust path to match your data
path = os.path.expanduser("~/timeline/data/entities/*/articles.preprocessed.jsonl")
files = glob.glob(path)

if files:
    print(f"Checking file: {files[0]}")
    with open(files[0], 'r') as f:
        first_line = f.readline()
        data = json.loads(first_line)
        print("Keys found:", list(data.keys()))
        print("Sample data:", data)
else:
    print("No files found!")