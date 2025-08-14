# Reddit Style Discussion System

AI-powered securities analysis system with autonomous agent discussions.

## Installation

```bash
pip install -r requirements.txt
```

## Environment Setup

Create a `.env` file in the project root:

```env
GOOGLE_API_KEY=your_google_api_key_here
GOOGLE_CUSTOM_SEARCH_ENGINE_ID=your_custom_search_engine_id_here

GEMINI_API_KEY=your_gemini_api_key_here

OPENAI_API_KEY=your_openai_api_key_here

HYPERCLOVA_API_KEY=nv-your_api_key_here
HYPERCLOVA_ENDPOINT=https://clovastudio.stream.ntruss.com/testapp/v1/chat-completions/HCX-003
```

## Usage

```bash
# Basic execution
python main.py

# With specific query
python main.py --query "Samsung Electronics semiconductor outlook"

# Using different models
python main.py --model gemini
python main.py --model openai

# Use server
python web_app.py
```

## Output

- `final_report.txt` - Final analysis report
- `output.csv` - Discussion data
- `database/debate_db.json` - Discussion records
