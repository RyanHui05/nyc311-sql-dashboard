"""Shared helpers: paths and a PostgreSQL connection to the project's local cluster."""
import os
import psycopg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
SQL = os.path.join(ROOT, "sql")
OUT = os.path.join(ROOT, "outputs")
DSN = os.environ.get("NYC311_DSN", "host=localhost port=5433 user=analyst dbname=nyc311")


def connect(autocommit=True):
    return psycopg.connect(DSN, autocommit=autocommit)


def run_sql_file(con, path):
    with open(path, encoding="utf-8") as f:
        con.execute(f.read())


def query_df(con, sql, params=None):
    import pandas as pd
    cur = con.execute(sql, params)
    cols = [d.name for d in cur.description]
    return pd.DataFrame(cur.fetchall(), columns=cols)
