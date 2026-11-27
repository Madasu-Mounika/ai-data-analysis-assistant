import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel

from profiler import load_dataframe
from sandbox import run_analysis_code

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

CANDIDATE_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
]

class AnalysisPlan(BaseModel):
    pandas_code: str
    chart_recommended: bool

def _call_gemini_structured(prompt: str, system_instruction: str, schema: type[BaseModel]):
    last_err = None
    for model_name in CANDIDATE_MODELS:
        for attempt in range(2):
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=schema,
                        temperature=0.1,
                    ),
                )
                return res.parsed, model_name
            except APIError as e:
                last_err = e
                if "503" in str(e) and attempt == 0:
                    time.sleep(1.5)
                    continue
                break
    raise RuntimeError(f"Gemini models unavailable: {last_err}")

def _generate_explanation(question: str, computed_output: dict) -> str:
    prompt = (
        f"User Question: {question}\n"
        f"Computed Data Result: {str(computed_output)[:2000]}\n\n"
        "Write a concise 2-3 sentence business explanation of this finding using only the numbers above."
    )
    for model_name in CANDIDATE_MODELS:
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.2),
            )
            return res.text.strip()
        except APIError:
            continue
    return "Analysis completed successfully."

def analyze_question(filepath: str, profile_json: str, question: str) -> dict:
    df = load_dataframe(filepath)

    system_prompt = (
        "You are a senior Python data analyst. Write clean Pandas and Plotly Express (`px`) code "
        "using the preloaded DataFrame `df` (and `pd`, `np`, `px`, `go`). "
        "Do NOT write import statements or file I/O. "
        "Store the final answer (DataFrame, Series, or scalar) in a variable named `result`. "
        "Whenever comparing categories, trends, or rankings, create an informative Plotly chart in `fig`; "
        "otherwise set `fig = None`."
    )

    error_feedback = ""
    last_code = ""
    execution_out = None
    model_used = ""

    # Up to 2 attempts: initial generation + 1 automatic self-healing fix if code errors
    for _ in range(2):
        prompt = f"Dataset Profile:\n{profile_json}\n\nQuestion: {question}"
        if error_feedback:
            prompt += f"\n\nPrevious code:\n{last_code}\nFailed with error:\n{error_feedback}\nFix the code."

        plan, model_used = _call_gemini_structured(prompt, system_prompt, AnalysisPlan)
        last_code = plan.pandas_code

        try:
            execution_out = run_analysis_code(df, last_code)
            break
        except Exception as exec_err:
            error_feedback = f"{type(exec_err).__name__}: {str(exec_err)}"

    if execution_out is None:
        raise ValueError(f"Could not execute valid analysis code: {error_feedback}")

    explanation = _generate_explanation(question, execution_out["output"])

    return {
        "question": question,
        "pandas_code": last_code,
        "result": execution_out["output"],
        "chart": execution_out["chart"],
        "explanation": explanation,
        "model_used": model_used,
    }
class SuggestedQuestions(BaseModel):
    questions: list[str]


def generate_auto_report(filepath: str, profile_json: str) -> list[dict]:
    """Generates 4 diverse EDA questions from the schema and executes each one."""
    prompt = (
        f"Dataset Profile:\n{profile_json}\n\n"
        "Generate exactly 4 distinct, high-value analytical questions for this dataset "
        "(covering rankings, category breakdowns, distributions, or correlations) "
        "where each question benefits from a clear Plotly visualization."
    )
    system_instruction = (
        "Return 4 concise, specific business questions answerable from the columns in Dataset Profile."
    )

    plan, _ = _call_gemini_structured(prompt, system_instruction, SuggestedQuestions)
    results = []
    for q in plan.questions[:4]:
        try:
            analysis = analyze_question(filepath, profile_json, q)
            results.append(analysis)
        except Exception:
            continue
    return results