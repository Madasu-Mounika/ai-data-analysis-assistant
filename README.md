# AI Data Analysis Assistant

A full-stack natural-language Business Intelligence (BI) web application that lets users upload CSV or Excel datasets, inspect automated schema profiles, ask analytical questions in plain English, and receive interactive Plotly visualizations, tabular/scalar results, and grounded AI explanations backed by an AST-validated Python execution sandbox.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Problem Statement](#problem-statement)
3. [Key Features](#key-features)
4. [Technology Stack](#technology-stack)
5. [System Architecture](#system-architecture)
6. [Project Folder Structure](#project-folder-structure)
7. [Installation and Setup Instructions](#installation-and-setup-instructions)
8. [Environment Variables Configuration](#environment-variables-configuration)
9. [How to Run the Project](#how-to-run-the-project)
10. [API Endpoints](#api-endpoints)
11. [Screenshots](#screenshots)
12. [Future Enhancements](#future-enhancements)
13. [Author Information](#author-information)

---

## Project Overview

**AI Data Analysis Assistant** bridges the gap between raw tabular spreadsheets and actionable data insights. Users upload `.csv`, `.xlsx`, or `.xls` files through a React dashboard, which triggers backend dataset profiling (`pandas` + `openpyxl`) and stores dataset metadata in SQLite.

When a user submits a natural-language question—or triggers the one-click **Auto-Generate EDA Report**—the Flask backend sends the dataset schema profile (never exposing raw private file paths) to Google's Gemini models using structured JSON output (`pydantic` schemas). Gemini generates Pandas and Plotly Express/Graph Objects code, which is verified by a Python Abstract Syntax Tree (`ast`) validator and executed inside a restricted namespace. If execution raises an error, a self-healing retry loop feeds the traceback back to the model for an automatic fix before summarizing the computed numbers into a concise business explanation.

---

## Problem Statement

Exploring unfamiliar datasets and answering ad-hoc business questions typically requires writing repetitive Pandas aggregations and visualization boilerplate, creating a barrier for non-technical stakeholders and slowing down exploratory data analysis (EDA) for analysts. On the other hand, executing LLM-generated code directly on a server introduces security risks (arbitrary file access, OS command execution, or unsafe imports) and reliability issues when generated code contains syntax or runtime bugs.

This project addresses both challenges by:
- Translating natural-language questions into deterministic Pandas computations and interactive Plotly charts grounded in actual dataset schemas.
- Enforcing static AST validation and a restricted built-ins sandbox prior to code execution, paired with an automatic error-recovery pass and persistent query history.

---

## Key Features

- **Drag-and-Drop Dataset Ingestion:** Upload `.csv`, `.xlsx`, and `.xls` files with server-side validation, UUID-prefixed safe filenames, and persistent storage.
- **Automated Dataset Profiling:** Computes row and column counts, column data types, null counts, unique counts, numeric summary statistics (`min`, `max`, `mean`), top 5 sample values for non-numeric columns, and a 5-row data preview.
- **Natural Language to Pandas & Plotly:** Uses Gemini structured outputs (`AnalysisPlan`) to generate Pandas and Plotly Express (`px`) / Graph Objects (`go`) code tailored to the active dataset's schema.
- **AST-Validated Execution Sandbox:** Parses generated code with Python's `ast` module to block `import` statements, `global`/`nonlocal`/`del`, dunder attributes (`__*`), and dangerous built-ins/modules (`open`, `exec`, `eval`, `os`, `sys`, `subprocess`, `socket`, etc.) before running in a restricted `exec` scope.
- **Self-Healing Code Retry & Model Fallback:** Automatically retries execution once by feeding any runtime exception back to Gemini to repair the code, while rotating across configured candidate models with transient `503` retry handling.
- **One-Click Auto-EDA Report:** Generates 4 diverse analytical questions from the dataset profile and executes each end-to-end to populate charts, tables, and summaries automatically.
- **Grounded Natural-Language Explanations:** Summarizes computed numeric/tabular outputs into concise 2–3 sentence explanations.
- **Interactive Visualization & Code Transparency:** Renders interactive Plotly charts (`react-plotly.js`), scalar KPI boxes, formatted result tables (capped at 50 rows), and a toggleable viewer for the generated Pandas code.
- **Dataset & Query History Management:** Persists uploaded datasets and `QueryLog` history in SQLite, with sidebar search filtering and cascading dataset deletion (removing database logs and uploaded files).

---

## Technology Stack

| Layer | Technologies & Libraries |
| :--- | :--- |
| **Frontend** | React 19 (`react`, `react-dom`), Vite 8 (`@vitejs/plugin-react`), Axios, `plotly.js`, `react-plotly.js`, Oxlint |
| **Backend** | Python 3.12, Flask 3, Flask-CORS, Flask-SQLAlchemy, SQLAlchemy 2, Werkzeug, `python-dotenv` |
| **AI / LLM Integration** | Google GenAI SDK (`google-genai`), Pydantic (`BaseModel` structured JSON schemas), Gemini models (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`) |
| **Data Processing & Visualization** | Pandas, NumPy, OpenPyXL, Plotly (Python & JS) |
| **Database & Storage** | SQLite (`backend/analytics.db`) + local filesystem (`backend/uploads/`) |

---

## System Architecture

```mermaid
flowchart LR
    User["User (React + Vite UI)"] -->|Upload CSV/Excel| UploadAPI["Flask API (/api/upload)"]
    UploadAPI --> Profiler["profiler.py (Pandas + OpenPyXL)"]
    Profiler --> DB[("SQLite (analytics.db)")]
    UploadAPI --> Files[("Local Storage (uploads/)")]

    User -->|Ask Question / Auto-EDA| QueryAPI["Flask API (/query or /auto-report)"]
    QueryAPI --> Analyzer["analyzer.py (Orchestrator)"]
    Analyzer -->|Schema Profile + Prompt| Gemini["Google Gemini API (Structured JSON)"]
    Gemini -->|Generated Pandas/Plotly Code| Sandbox["sandbox.py (AST Validator + Restricted exec)"]
    Sandbox -->|Runtime Error (Attempt 1)| Analyzer
    Sandbox -->|Result + Plotly JSON| Analyzer
    Analyzer -->|Computed Result| Gemini
    Gemini -->|2-3 Sentence Explanation| Analyzer
    Analyzer --> DB
    Analyzer -->|JSON Response| User
```

### Request Flow Summary

1. **Upload & Profile:** `POST /api/upload` saves the uploaded file to `backend/uploads/`, loads it via `profiler.load_dataframe()`, computes schema statistics and preview rows via `profiler.profile_dataset()`, and saves a `Dataset` record in SQLite.
2. **Code Generation:** `analyzer.analyze_question()` sends the stored `profile_json` and user question to Gemini via `google-genai` with `response_schema=AnalysisPlan`.
3. **Sandboxed Execution:** `sandbox.run_analysis_code()` runs `validate_code_ast()` and executes the code with `df.copy()`, `pd`, `np`, `px`, `go`, and a whitelist of safe built-ins. If execution fails on the first attempt, `analyze_question()` sends the error back to Gemini for one self-healing retry.
4. **Explanation & Persistence:** `_generate_explanation()` produces a short summary from the computed output, and `app.py` stores the question, code, result JSON, Plotly chart JSON, and explanation in `QueryLog`.

---

## Project Folder Structure

```text
ai-data-analyst/
├── .gitignore
├── README.md
├── backend/
│   ├── .env                      # Environment variables (not committed)
│   ├── .gitignore
│   ├── analytics.db              # SQLite database (auto-created on startup)
│   ├── analyzer.py               # Gemini orchestration, self-healing retry & auto-EDA
│   ├── app.py                    # Flask app initialization and REST API routes
│   ├── models.py                 # SQLAlchemy Dataset and QueryLog models
│   ├── profiler.py               # CSV/Excel loading and dataset schema profiling
│   ├── sandbox.py                # AST validator and restricted Python exec sandbox
│   └── uploads/                  # Uploaded CSV/Excel files (created at runtime)
└── frontend/
    ├── .gitignore
    ├── .oxlintrc.json            # Oxlint configuration
    ├── index.html                # Vite HTML entry point
    ├── package.json              # Frontend dependencies and scripts
    ├── package-lock.json
    ├── vite.config.js            # Vite + React plugin configuration
    ├── public/
    │   ├── favicon.svg
    │   └── icons.svg
    └── src/
        ├── App.css               # Dashboard, sidebar, table, and card styling
        ├── App.jsx               # Main React UI, API calls, and Plotly ResultCard
        ├── index.css             # Base CSS entry
        └── main.jsx              # React root mount
```

---

## Installation and Setup Instructions

### Prerequisites (Windows)

- **Python 3.12+** (with `pip` and `venv`)
- **Node.js 20+** and **npm** (tested with Node.js v24.15.0 and npm 11.12.1)
- A **Google Gemini API Key**

### 1. Clone the Repository

```powershell
git clone https://github.com/Madasu-Mounika/ai-data-analysis-assistant.git
cd ai-data-analysis-assistant
```

### 2. Backend Setup (Windows PowerShell)

Create and activate a virtual environment inside `backend/`, then install the required Python packages:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install flask flask-cors flask-sqlalchemy python-dotenv google-genai pydantic pandas numpy plotly openpyxl
```

> **Note:** If PowerShell blocks script execution when activating the virtual environment, run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once, or use `.\venv\Scripts\activate.bat` in Command Prompt (`cmd`).

### 3. Frontend Setup (Windows PowerShell)

Open a new terminal in the project root, navigate to `frontend/`, and install npm packages:

```powershell
cd frontend
npm install
```

---

## Environment Variables Configuration

Create a `.env` file inside the `backend/` directory before starting the Flask server:

```env
GEMINI_API_KEY=your_google_gemini_api_key_here
```

| Variable | Location | Required | Description |
| :--- | :--- | :--- | :--- |
| `GEMINI_API_KEY` | `backend/.env` | Yes | API key used by `google.genai.Client` in `backend/app.py` and `backend/analyzer.py` for code generation, model listing, and explanations. |

> **Security Note:** Never commit `backend/.env` or hardcode API keys in source files. Both `.gitignore` and `backend/.gitignore` exclude `.env` files from version control.

---

## How to Run the Project

Run the backend and frontend servers in two separate terminals:

### Terminal 1 — Start the Flask Backend

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python app.py
```

- Initializes SQLite tables (`analytics.db`) via `db.create_all()` on startup.
- Runs the Flask development server at `http://127.0.0.1:5000`.

### Terminal 2 — Start the React + Vite Frontend

```powershell
cd frontend
npm run dev
```

- Starts the Vite dev server (typically at `http://localhost:5173`).
- Open the printed local URL in your browser. The frontend communicates directly with `http://127.0.0.1:5000/api`.

### Additional Frontend Scripts

```powershell
# Lint frontend code with Oxlint
npm run lint

# Build production bundle into frontend/dist/
npm run build

# Preview the production build locally
npm run preview
```

---

## API Endpoints

Base URL: `http://127.0.0.1:5000/api`

| Method | Endpoint | Description | Request Body / Params |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/upload` | Uploads a `.csv`, `.xlsx`, or `.xls` file, profiles it, and stores it in SQLite. | `multipart/form-data` with `file` field |
| `GET` | `/api/datasets` | Lists all uploaded datasets ordered by upload timestamp (descending). | None |
| `GET` | `/api/datasets/<dataset_id>` | Retrieves a dataset's metadata, schema profile, and full `QueryLog` history. | Path param: `dataset_id` (`int`) |
| `DELETE` | `/api/datasets/<dataset_id>` | Deletes a dataset, its `QueryLog` entries, and the file in `backend/uploads/`. | Path param: `dataset_id` (`int`) |
| `POST` | `/api/datasets/<dataset_id>/query` | Generates, validates, and executes Pandas/Plotly code for a question and logs the result. | JSON: `{ "question": "..." }` |
| `POST` | `/api/datasets/<dataset_id>/auto-report` | Generates 4 EDA questions from the dataset profile and executes each one. | None |
| `GET` | `/api/models` | Lists available Gemini models supporting `generateContent`. | None |
| `POST` | `/api/datasets/<dataset_id>/test-plan` | Diagnostic endpoint that returns a structured `CodePlanSchema` without executing code. | JSON: `{ "question": "..." }` (optional) |

---

## Screenshots

> Add screenshots of your running application (e.g., dataset profiling view, interactive Plotly charts, Auto-EDA report, and generated Pandas code toggle) inside a `docs/screenshots/` folder and link them here:

```markdown
<!-- Example:
![Dashboard & Dataset Profile](docs/screenshots/dashboard-profile.png)
![Natural Language Query & Plotly Chart](docs/screenshots/query-chart.png)
-->
```

---

## Future Enhancements

- Add a `backend/requirements.txt` for single-command Python dependency installation (`pip install -r requirements.txt`).
- Move `API_BASE` in `frontend/src/App.jsx` to a Vite environment variable (`VITE_API_BASE_URL`) for flexible deployment.
- Support exporting generated charts and EDA reports to PNG, PDF, or CSV.
- Add multi-turn conversational follow-ups referencing previous query results and user authentication for multi-user workspaces.
- Enforce execution timeouts and memory limits via isolated subprocess/container workers alongside AST validation.

---

## Author Information

- **Author:** Madasu Mounika
- **GitHub:** [Madasu-Mounika](https://github.com/Madasu-Mounika)
- **Repository:** [ai-data-analysis-assistant](https://github.com/Madasu-Mounika/ai-data-analysis-assistant)
