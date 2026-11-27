import json
import pandas as pd

def load_dataframe(filepath: str) -> pd.DataFrame:
    if filepath.lower().endswith(".csv"):
        return pd.read_csv(filepath)
    elif filepath.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(filepath)
    raise ValueError("Unsupported file format. Upload .csv or .xlsx")

def profile_dataset(df: pd.DataFrame) -> dict:
    columns_info = []
    for col in df.columns:
        series = df[col]
        col_meta = {
            "name": str(col),
            "dtype": str(series.dtype),
            "null_count": int(series.isna().sum()),
            "unique_count": int(series.nunique(dropna=True))
        }
        if pd.api.types.is_numeric_dtype(series):
            col_meta["min"] = None if series.dropna().empty else round(float(series.min()), 4)
            col_meta["max"] = None if series.dropna().empty else round(float(series.max()), 4)
            col_meta["mean"] = None if series.dropna().empty else round(float(series.mean()), 4)
        else:
            top_vals = series.dropna().astype(str).value_counts().head(5).index.tolist()
            col_meta["sample_values"] = top_vals

        columns_info.append(col_meta)

    preview_rows = json.loads(df.head(5).to_json(orient="records", date_format="iso"))

    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": columns_info,
        "preview_rows": preview_rows
    }