from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Dataset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    filepath = db.Column(db.String(500), nullable=False)
    row_count = db.Column(db.Integer, nullable=False)
    col_count = db.Column(db.Integer, nullable=False)
    profile_json = db.Column(db.Text, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    queries = db.relationship("QueryLog", backref="dataset", cascade="all, delete-orphan")

class QueryLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("dataset.id"), nullable=False)
    question = db.Column(db.Text, nullable=False)
    pandas_code = db.Column(db.Text, nullable=False)
    result_json = db.Column(db.Text)
    chart_json = db.Column(db.Text)
    explanation = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)