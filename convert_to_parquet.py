import os
import datetime
import pandas as pd

DATA_BASE_PATH = "informes_data"

def sanitize_cell(val):
    if pd.isna(val):
        return None
    if isinstance(val, (datetime.time, datetime.datetime, pd.Timestamp)):
        total_mins = val.hour * 60 + val.minute
        return f"{total_mins}:{val.second:02d}"
    return str(val)

def make_unique_cols(cols):
    out = []
    seen = {}
    for c in cols:
        name = str(c).strip()
        if name in seen:
            seen[name] += 1
            out.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 0
            out.append(name)
    return out

def convert_all():
    converted = 0
    skipped = 0
    errors = 0

    for root, dirs, files in os.walk(DATA_BASE_PATH):
        folder_name = os.path.basename(root).lower()
        is_headerless = folder_name in ("raw", "aggregate")
        is_headed = folder_name in ("individual", "aggregate_individual")

        if not (is_headerless or is_headed):
            continue

        for f in files:
            if not f.endswith(".xlsx") or f.startswith("~$"):
                continue

            xlsx_path = os.path.join(root, f)
            pq_path = xlsx_path[:-5] + ".parquet"

            # Skip if valid parquet already exists
            if os.path.exists(pq_path) and os.path.getsize(pq_path) > 0:
                if os.path.getmtime(pq_path) >= os.path.getmtime(xlsx_path):
                    skipped += 1
                    continue

            try:
                if is_headerless:
                    df = pd.read_excel(xlsx_path, header=None)
                    df.columns = [str(c) for c in df.columns]
                    for col in df.columns:
                        df[col] = df[col].apply(sanitize_cell)
                else:
                    df = pd.read_excel(xlsx_path)
                    df.columns = make_unique_cols(df.columns)
                    for col in df.columns:
                        if df[col].dtype == "object":
                            df[col] = df[col].apply(lambda x: None if pd.isna(x) else str(x))

                df.to_parquet(pq_path, index=False, engine="pyarrow")
                converted += 1
                if converted % 100 == 0:
                    print(f"Converted {converted} files...")
            except Exception as e:
                # Remove incomplete file if write failed
                if os.path.exists(pq_path):
                    try: os.remove(pq_path)
                    except Exception: pass
                print(f"[SKIP/ERROR] {xlsx_path}: {e}")
                errors += 1

    print(f"\nDone! Converted: {converted} | Skipped: {skipped} | Errors: {errors}")

if __name__ == "__main__":
    convert_all()