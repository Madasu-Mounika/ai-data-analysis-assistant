# AI Data Analysis Assistant

A full-stack natural language Business Intelligence (BI) web application that allows users to upload CSV/Excel datasets, ask analytical questions in plain English, and generate interactive Plotly visualizations, tabular summaries, and executive insights backed by AST-validated Python execution.

## Key Features

- **Natural Language to Pandas/Plotly**: Translates plain-English questions into deterministic Pandas queries and interactive Plotly Express charts via structured Pydantic JSON outputs.
- **1-Click Auto-EDA Report**: Automatically inspects the dataset schema, proposes 4 diverse analytical questions (rankings, breakdowns, distributions, correlations), and renders a multi-chart executive dashboard in one click.
- **AST Security Sandbox**: Parses LLM-generated Python code into an Abstract Syntax Tree before execution, blocking `import` statements, dunder attributes, and OS/file builtins (`os`, `sys`, `open`, `subprocess`, `eval`, `exec`).
- **Token-Efficient Schema Profiling**: Extracts column names, data types, null counts, summary statistics (`min`, `max`, `mean`), and 5 preview rows so prompt sizes stay constant regardless of dataset row count.
- **Self-Healing Execution & Model Fallback**: Automatically feeds runtime Pandas tracebacks back to Gemini for self-correction and routes across multiple Flash models (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`) to handle demand spikes.
- **Persistent Workspace**: Stores dataset profiles, uploaded files, and query history in SQLite with drag-and-drop uploads, dataset filtering, and one-click deletion.

## Architecture

```text
React + Vite Frontend (http://localhost:5173)
        │  REST API (Multipart Upload & JSON)
        ▼
Flask Backend ([http://127.0.0.1:5000](http://127.0.0.1:5000))
  ├── profiler.py  ──► Extracts metadata, summary stats & 5 sample rows
  ├── analyzer.py  ──► Gemini structured code plan + self-healing retry + insight summary
  ├── sandbox.py   ──► AST static validator + isolated exec() with Pandas & Plotly
  └── SQLite DB    ──► Persists Dataset profiles & QueryLog history

## Tech Stack
Frontend: React, Vite, Axios, Plotly.js (react-plotly.js)

Backend: Python, Flask, Flask-SQLAlchemy, Flask-CORS, Pydantic

AI & Data Processing: Google GenAI SDK (google-genai), Pandas, NumPy, Plotly, OpenPyXL

Database: SQLite

## Project Structure
ai-data-analyst/
├── backend/
│   ├── app.py              # Flask REST API routes & SQLAlchemy models
│   ├── profiler.py         # CSV/Excel loader & metadata schema profiler
│   ├── analyzer.py         # Gemini structured code planner, retry loop & auto-EDA
│   ├── sandbox.py
   # AST security validator & isolated code executor
│   └── uploads/            # Uploaded CSV/Excel storage
├── frontend/
│   ├── src/
│   │   ├── App.jsx         # Main workspace, sidebar, query feed & Plotly renderer
│   │   ├── App.css         # Responsive dashboard & sticky sidebar styles
│   │   └── index.css       # Full-bleed layout reset
│   └── package.json
├── .gitignore
└── README.md

## Local Setup & Installation
1. Clone the Repository
2. Backend Setup (Flask)
cd backend
python -m venv venv
venv\Scripts\activate
pip install flask flask-sqlalchemy flask-cors pandas numpy openpyxl plotly google-genai pydantic python-dotenv

Create a .env file inside backend/:
GEMINI_API_KEY=your_google_ai_studio_api_key

Start the backend server:
python app.py

3. Frontend Setup (React + Vite)
Open a second terminal:

Bash
cd frontend
npm install
npm run dev
