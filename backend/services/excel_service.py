import io
from pathlib import Path

import pandas as pd

from config import COLUMNS


def read_excel_bytes(content: bytes) -> pd.DataFrame:
    df = pd.read_excel(io.BytesIO(content))
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans le fichier Excel : {', '.join(missing)}")
    return df[COLUMNS].copy()


def read_excel_file(path: Path) -> pd.DataFrame:
    return read_excel_bytes(path.read_bytes())


def df_to_records(df: pd.DataFrame) -> list[dict]:
    records = []
    for _, row in df.iterrows():
        record = {}
        for col in COLUMNS:
            val = row[col]
            if pd.isna(val):
                record[col] = None
            elif col == "Score /10":
                record[col] = int(val)
            elif col == "Date publication":
                if hasattr(val, "strftime"):
                    record[col] = val.strftime("%Y-%m-%d")
                else:
                    record[col] = str(val)
            else:
                record[col] = str(val)
        records.append(record)
    return records


def records_to_dataframe(records: list[dict]) -> pd.DataFrame:
    rows = []
    for r in records:
        row = {col: r.get(col) for col in COLUMNS}
        rows.append(row)
    return pd.DataFrame(rows, columns=COLUMNS)


def export_excel_bytes(existing_df: pd.DataFrame, new_records: list[dict]) -> bytes:
    new_df = records_to_dataframe(new_records)
    combined = pd.concat([existing_df, new_df], ignore_index=True)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        combined.to_excel(writer, index=False, sheet_name="Veille")
    buffer.seek(0)
    return buffer.getvalue()


def get_next_id(df: pd.DataFrame) -> int:
    if df.empty or df["ID"].isna().all():
        return 1
    return int(df["ID"].max()) + 1


def get_existing_urls_titles(df: pd.DataFrame) -> tuple[set[str], set[str]]:
    urls = set()
    titles = set()
    for _, row in df.iterrows():
        if pd.notna(row.get("URL")):
            urls.add(str(row["URL"]).strip().lower().rstrip("/"))
        if pd.notna(row.get("Titre")):
            titles.add(str(row["Titre"]).strip().lower())
    return urls, titles
