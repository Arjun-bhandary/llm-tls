import os
import re

# Files to patch
TARGET_FILES = ["/home/sayantan-am/llm-tls/LLM-TLS/topicTLS/generate_events.py", "/home/sayantan-am/llm-tls/LLM-TLS/topicTLS/generate_clusters.py"]
def patch_file(filename):
    if not os.path.exists(filename):
        print(f"[SKIP] {filename} not found.")
        return

    with open(filename, "r") as f:
        content = f.read()

    # Check if already patched
    if "client = OpenAI" in content:
        print(f"[OK] {filename} seems already patched.")
        return

    print(f"[PATCHING] {filename}...")

    # 1. Update Imports
    # Change 'import openai' to 'from openai import OpenAI'
    content = re.sub(r"^import openai", "from openai import OpenAI", content, flags=re.MULTILINE)

    # 2. Update Client Initialization
    # Finds 'openai.api_base = ...' and replaces it with 'client = OpenAI(...)'
    # We capture the URL part to reuse it.
    # This regex handles typical: openai.api_base = f"http://localhost:{args.port}/v1"
    pattern_base = r"openai\.api_base\s*=\s*(.*)"
    replacement_base = r"client = OpenAI(api_key='EMPTY', base_url=\1)"

    if re.search(pattern_base, content):
        content = re.sub(pattern_base, replacement_base, content)
        # Remove the old api_key line if it exists
        content = re.sub(r"openai\.api_key\s*=\s*.*", "", content)
    else:
        # Fallback if api_base isn't explicit (insert after imports)
        print("  [WARN] Could not find explicit api_base setting. Inserting default client init.")
        content = content.replace("from openai import OpenAI", "from openai import OpenAI\nclient = OpenAI(api_key='EMPTY', base_url='http://localhost:8000/v1')")

    # 3. Update Generation Call
    content = content.replace("openai.ChatCompletion.create", "client.chat.completions.create")

    # 4. Update Response Access (Dict to Object)
    # response['choices'][0]['message']['content'] -> response.choices[0].message.content
    content = content.replace("['choices'][0]['message']['cogenerate_events.pyntent']", ".choices[0].message.content")
    content = content.replace('["choices"][0]["message"]["content"]', ".choices[0].message.content")

    # Handle simple dict access if split across lines or variables
    content = content.replace("['choices']", ".choices")
    content = content.replace("['message']", ".message")
    content = content.replace("['content']", ".content")

    with open(filename, "w") as f:
        f.write(content)
    print(f"[SUCCESS] Patched {filename}")

if __name__ == "__main__":
    for tf in TARGET_FILES:
        patch_file(tf)