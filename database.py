import os
import pandas as pd

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USERNAME = os.getenv("DB_USERNAME", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "lumineia_db")

DATABASE_URL = (
    f"mysql+pymysql://{DB_USERNAME}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

engine = create_engine(DATABASE_URL)


def get_tables():
    inspector = inspect(engine)
    return inspector.get_table_names()


def read_table(table_name):
    query = text(f"SELECT * FROM `{table_name}`")
    return pd.read_sql(query, engine)


def get_database_summary():
    tables = get_tables()
    summary = []

    for table in tables:
        df = read_table(table)
        summary.append({
            "table": table,
            "rows": len(df),
            "columns": len(df.columns),
            "duplicates": int(df.duplicated().sum())
        })

    return summary