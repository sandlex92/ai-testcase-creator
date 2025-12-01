# AI Test Case Creator

An AI-powered tool that converts **user stories** into **structured, ready-to-review test cases** using LLMs.  
Supports **OpenAI**, **Groq**, and **HuggingFace** with an **automatic fallback chain**, ensuring generation works even if a provider is unavailable or rate-limited.

Built for **QA Engineers, Test Automation Engineers, SDETs, and Developers** who want to speed up test design with AI.

---

# 🚀 Features

### 🔁 Multi-Provider Fallback  
Automatically switches between providers in order:  
**OpenAI → Groq → HuggingFace**  
This means:
- No single-point failure  
- Works even without OpenAI credits  
- Groq & HF models provide free/low-cost alternatives  

### 🔐 Secure API Key Handling  
- Keys are **never stored**
- Accepted via hidden terminal input
- Safe for demos and public machines

### 🧠 Smart JSON Extraction  
Model output is often messy.  
This project includes a **custom JSON parser** that handles:
- Extra markdown  
- Reasoning text  
- Code fences  
- Non-JSON noise  

### 🏗️ CLI + Optional Web UI  
- CLI for automation & scripts  
- Flask web UI for demos  

### ⚙️ Highly Customizable  
- Choose providers  
- Choose models  
- Set number of test cases  
- Configure token limits & creativity  

---

# 📦 Installation

```bash
git clone https://github.com/<your-username>/ai-testcase-creator.git
cd ai-testcase-creator

python3 -m venv .venv
source .venv/bin/activate        # macOS/Linux
# .venv\Scripts\activate         # Windows

pip install --upgrade pip
pip install -r requirements.txt
```
---

# ▶️ Usage (CLI)   ← YOUR CLI USAGE SECTION GOES HERE
```bash
python3 src/generate_testcases.py \
  --input examples/sample_input.txt \
  --out examples/sample_output.json \
  --num 6
```
You will be prompted for API keys (OpenAI, Groq, HuggingFace). 
Press **Enter** to skip any provider.
The tool will try providers in this order by default:
**openai** → **groq** → **huggingface**.
### Useful Options

Set provider order:
```
--providers groq,openai,huggingface

```
Choose a specific model:
```
--groq-model groq/compound
--model gpt-4o-mini

```
Use a HuggingFace model:
```
--hf-model-url "https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2"

```
---
# 🌐 Usage (Flask Web Interface)
```
python3 src/app.py

```
Open in your browser:
```
http://localhost:5000

```
### Paste your user story → click generate → test cases appear instantly.

---
# 🧩 Project Structure
```
ai-testcase-creator/
│
├── src/
│   ├── generate_testcases.py      # CLI tool
│   ├── llm_client.py              # Multi-provider LLM fallback engine
│   ├── prompt_templates.py        # System + user prompts
│   ├── utils.py                   # Smart JSON extraction logic
│   └── app.py                     # Flask web server
│
├── examples/
│   ├── sample_input.txt
│   └── sample_output.json
│
├── tests/                         # JSON parsing tests
│
├── requirements.txt
├── .gitignore
├── README.md
└── LICENSE
```
---
# 🎯 Summary
This project helps QA and automation teams:

- Reduce time writing test cases

- Standardize coverage

- Integrate AI safely

- Leverage multiple AI providers without rewriting code

If you like this project, ⭐ star the repo and share it!