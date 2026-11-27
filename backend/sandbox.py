import ast
import json
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

FORBIDDEN_NODES = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.Delete)
FORBIDDEN_NAMES = {
    "open", "exec", "eval", "compile", "__import__",
    "os", "sys", "subprocess", "shutil", "pathlib", "socket"
}

def validate_code_ast(code: str) -> None:
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, FORBIDDEN_NODES):
            raise ValueError(f"Blocked syntax: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            raise ValueError(f"Blocked identifier: {node.id}")
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError(f"Blocked dunder attribute: {node.attr}")

def run_analysis_code(df: pd.DataFrame, code: str) -> dict:
    validate_code_ast(code)

    safe_builtins = {
        "len": len, "sum": sum, "min": min, "max": max, "round": round,
        "abs": abs, "sorted": sorted, "enumerate": enumerate, "zip": zip,
        "range": range, "int": int, "float": float, "str": str,
        "bool": bool, "list": list, "dict": dict, "set": set, "tuple": tuple
    }
    local_env = {"df": df.copy(), "pd": pd, "np": np, "px": px, "go": go}

    exec(code, {"__builtins__": safe_builtins}, local_env)

    result = local_env.get("result")
    fig = local_env.get("fig")

    if isinstance(result, pd.DataFrame):
        clean_df = result.head(50).where(pd.notnull(result), None)
        formatted_result = {"type": "table", "data": clean_df.to_dict(orient="records")}
    elif isinstance(result, pd.Series):
        series_df = result.reset_index().head(50)
        clean_df = series_df.where(pd.notnull(series_df), None)
        formatted_result = {"type": "table", "data": clean_df.to_dict(orient="records")}
    elif isinstance(result, (np.generic,)):
        formatted_result = {"type": "scalar", "data": result.item()}
    else:
        formatted_result = {"type": "scalar", "data": str(result)}

    chart_json = json.loads(fig.to_json()) if fig is not None else None
    return {"output": formatted_result, "chart": chart_json}