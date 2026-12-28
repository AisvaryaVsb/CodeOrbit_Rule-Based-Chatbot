# RuleWise AI – Smart Conversations. Clear Responses. No Guesswork.

An advanced, explainable, context-aware **100% deterministic rule-based conversational assistant** built with **Python 3, Flask, SQLite, Bootstrap 5, Chart.js, and Pytest**.

> **Zero Generative AI / External LLM APIs:** Every response in RuleWise AI is generated strictly using Python rules, keyword/phrase/regex matching, priority scoring, and predefined templates.

---

## Key Features

- **Interactive Chat Assistant (`/chat`):** Real-time messaging, typing indicator, suggested question chips, response feedback (thumbs up/down), copy button, and TXT/JSON export.
- **Explainable Chatbot ("Why this response?"):** Inspect the actual Python engine execution trace — normalized text, typo corrections, extracted keywords, detected intent(s), winning Rule ID, matching method, priority, confidence score, and candidate rules.
- **14 Predefined Intents & Multi-Intent Recognition:** Greetings, Farewells, General Knowledge, Programming, Technology, Education, Motivation, Date & Time, Personal Introduction, Help & Support, Thanks, Casual Conversation, Feedback, and Unknown Intent.
- **Context-Aware Memory:** Remembers user name (`My name is Aisvarya`), preferences (`My favorite language is Python`), and previous intent for follow-up queries (`Tell me more`), with one-click memory reset.
- **Rule Management & Conflict Detection (`/rules`):** Protected admin CRUD for rules, pre-publish rule preview, enable/disable toggles, keyword/regex overlap conflict detection, and Unknown Query Intelligence.
- **Rule Testing Playground (`/playground`):** Split-screen single or multi-line batch testing without polluting live analytics.
- **Live Analytics Dashboard (`/analytics`):** Real-time SQLite-backed Chart.js visualizations and CSV export.
- **Pastel SaaS Dashboard (`/`) & Personalization (`/settings`):** Soft pastel UI (`#F4F5F4`, `#CDE5E1`, `#F8D5E8`, `#F9E5A5`, `#DED2EA`, `#267B75`), monthly chat activity calendar, light/dark theme toggle, and user nickname support.

---

## Project Structure

```text
RuleWise-AI/
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── chatbot/
│   ├── response_engine.py
│   ├── intent_detector.py
│   ├── context_manager.py
│   ├── text_processor.py
│   ├── sentiment_analyzer.py
│   ├── rule_validator.py
│   └── explanation_engine.py
├── rules/
│   ├── intents.json
│   ├── responses.json
│   └── keywords.json
├── database/
│   ├── db.py
│   └── schema.sql
├── routes/
│   ├── chat_routes.py
│   ├── admin_routes.py
│   ├── analytics_routes.py
│   └── history_routes.py
├── templates/
├── static/
└── tests/
```

---

## Installation & Execution

### 1. Create and activate a virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies
```powershell
pip install -r requirements.txt
```

### 3. Run the application
```powershell
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

- **Default Admin Login:** `admin` / `admin123` (configurable via `RULEWISE_ADMIN_USER` and `RULEWISE_ADMIN_PASS` environment variables; passwords are stored using Werkzeug PBKDF2 hashes in SQLite).

### 4. Run automated tests
```powershell
pytest -v
```

---

## Sample Conversations

- **User:** `Hello!`  
  **Bot:** `Hello! Welcome to RuleWise AI. How can I help you today?`
- **User:** `What is Python?`  
  **Bot:** `Python is a popular high-level programming language known for clean readability and versatility in web development, automation, AI, and data science.`
- **User:** `My name is Aisvarya.`  
  **Bot:** `Nice to meet you, Aisvarya! I'll remember your name for this session.`
- **User:** `What is my name?`  
  **Bot:** `Your name is Aisvarya.`
- **User:** `Explain hyperdimensional plasma lattices`  
  **Bot:** `I couldn't understand that question. Could you rephrase it?` *(Logged to Unknown Query Intelligence)*
