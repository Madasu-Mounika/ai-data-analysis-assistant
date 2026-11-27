import json
import os
import uuid
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS
from google import genai
from google.genai import types
from pydantic import BaseModel
from werkzeug.utils import secure_filename
from google.genai.errors import APIError
from analyzer import analyze_question, generate_auto_report
from models import Dataset, QueryLog, db
from profiler import load_dataframe, profile_dataset

load_dotenv()

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'analytics.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

class CodePlanSchema(BaseModel):
    pandas_code: str
    chart_type: str
    explanation_goal: str

@app.route("/api/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file part in request"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "No file selected"}), 400

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in {".csv", ".xlsx", ".xls"}:
        return jsonify({"error": "Only CSV and Excel files are supported"}), 400

    safe_name = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    filepath = os.path.join(UPLOAD_FOLDER, safe_name)
    file.save(filepath)

    try:
        df = load_dataframe(filepath)
        profile = profile_dataset(df)
    except Exception as e:
        os.remove(filepath)
        return jsonify({"error": f"Failed to parse file: {str(e)}"}), 400

    dataset = Dataset(
        filename=file.filename,
        filepath=filepath,
        row_count=profile["row_count"],
        col_count=profile["column_count"],
        profile_json=json.dumps(profile)
    )
    db.session.add(dataset)
    db.session.commit()

    return jsonify({
        "dataset_id": dataset.id,
        "filename": dataset.filename,
        "profile": profile
    }), 201

@app.route("/api/datasets", methods=["GET"])
def list_datasets():
    datasets = Dataset.query.order_by(Dataset.uploaded_at.desc()).all()
    return jsonify([
        {
            "id": d.id,
            "filename": d.filename,
            "row_count": d.row_count,
            "col_count": d.col_count,
            "uploaded_at": d.uploaded_at.isoformat()
        }
        for d in datasets
    ])
@app.route("/api/models", methods=["GET"])
def list_available_models():
    models = [
        m.name.replace("models/", "")
        for m in client.models.list()
        if "generateContent" in (m.supported_actions or [])
    ]
    return jsonify({"available_models": models})

@app.route("/api/datasets/<int:dataset_id>/test-plan", methods=["POST"])
def test_gemini_plan(dataset_id):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    question = request.json.get("question", "Summarize the top 5 rows.")
    candidate_models = [
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-4-neon",
        "gemma-4-31b-it",
        "gemini-3.8-flash",
        "gemini-4-hydrogen",
    ]

    last_error = None
    for model_name in candidate_models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=f"Dataset Schema:\n{dataset.profile_json}\n\nQuestion: {question}",
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Write Pandas code using dataframe `df` and assign the output to `result` "
                        "and an optional Plotly figure to `fig`. No import statements."
                    ),
                    response_mime_type="application/json",
                    response_schema=CodePlanSchema,
                    temperature=0.1
                )
            )
            data = response.parsed.model_dump()
            data["model_used"] = model_name
            return jsonify(data)
        except APIError as e:
            last_error = str(e)
            continue

    return jsonify({"error": "All models busy or unavailable", "details": last_error}), 503

@app.route("/api/datasets/<int:dataset_id>/query", methods=["POST"])
def run_dataset_query(dataset_id):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    question = (request.json or {}).get("question", "").strip()
    if not question:
        return jsonify({"error": "Question is required"}), 400

    try:
        analysis = analyze_question(dataset.filepath, dataset.profile_json, question)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

    log = QueryLog(
        dataset_id=dataset.id,
        question=question,
        pandas_code=analysis["pandas_code"],
        result_json=json.dumps(analysis["result"]),
        chart_json=json.dumps(analysis["chart"]) if analysis["chart"] else None,
        explanation=analysis["explanation"],
    )
    db.session.add(log)
    db.session.commit()

    analysis["query_id"] = log.id
    return jsonify(analysis)

@app.route("/api/datasets/<int:dataset_id>", methods=["GET"])
def get_dataset_details(dataset_id):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    history = [
        {
            "id": q.id,
            "question": q.question,
            "pandas_code": q.pandas_code,
            "result": json.loads(q.result_json) if q.result_json else None,
            "chart": json.loads(q.chart_json) if q.chart_json else None,
            "explanation": q.explanation,
            "created_at": q.created_at.isoformat(),
        }
        for q in QueryLog.query.filter_by(dataset_id=dataset.id).order_by(QueryLog.created_at.desc()).all()
    ]

    return jsonify({
        "id": dataset.id,
        "filename": dataset.filename,
        "profile": json.loads(dataset.profile_json),
        "history": history,
    })


@app.route("/api/datasets/<int:dataset_id>/auto-report", methods=["POST"])
def create_auto_report(dataset_id):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    try:
        items = generate_auto_report(dataset.filepath, dataset.profile_json)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

    saved_items = []
    for item in items:
        log = QueryLog(
            dataset_id=dataset.id,
            question=item["question"],
            pandas_code=item["pandas_code"],
            result_json=json.dumps(item["result"]),
            chart_json=json.dumps(item["chart"]) if item["chart"] else None,
            explanation=item["explanation"],
        )
        db.session.add(log)
        db.session.flush()
        item["query_id"] = log.id
        saved_items.append(item)

    db.session.commit()
    return jsonify({"generated_count": len(saved_items), "items": saved_items})

@app.route("/api/datasets/<int:dataset_id>", methods=["DELETE"])
def delete_dataset(dataset_id):
    dataset = db.session.get(Dataset, dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    # 1. Remove associated query logs first
    QueryLog.query.filter_by(dataset_id=dataset.id).delete()

    # 2. Remove the physical CSV/Excel file from uploads/
    if dataset.filepath and os.path.exists(dataset.filepath):
        try:
            os.remove(dataset.filepath)
        except OSError:
            pass

    # 3. Delete the dataset row from SQLite
    db.session.delete(dataset)
    db.session.commit()

    return jsonify({"deleted_id": dataset_id})

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)