"""Apply the RLS policies of sql/supabase_schema.sql to the live Supabase DB.

Tables already exist (created by SQLAlchemy create_all). Only the RLS DDL runs.
Each statement executes in its own transaction so a single failure can't abort
the rest. Comment-only fragments are skipped.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import text
from app.db import engine

SQL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sql", "supabase_schema.sql")
with open(SQL_PATH) as f:
    sql = f.read()

# Find the first real RLS statement (alter table ... enable row level security).
import re

start = sql.find("alter table public.profiles enable row level security")
rls_sql = sql[start:]

# Normalize: drop everything from the STORAGE comment onward (not RLS).
storage_marker = rls_sql.find("-- STORAGE")
if storage_marker != -1:
    rls_sql = rls_sql[:storage_marker]

# Strip ALL -- line comments first, THEN split on semicolons (a comment may
# contain a ';' which would otherwise fragment into a bogus statement).
clean_lines = []
for ln in rls_sql.splitlines():
    content = ln.split("--")[0]
    if content.strip():
        clean_lines.append(content)
no_comments = "\n".join(clean_lines)

stmts = [s.strip() for s in no_comments.split(";") if s.strip()]

ok = err = 0
for i, stmt in enumerate(stmts, 1):
    try:
        with engine.begin() as conn:
            conn.execute(text(stmt))
        ok += 1
        print(f"  [{i}] OK  {stmt[:55].replace(chr(10),' ')}")
    except Exception as e:
        err += 1
        print(f"  [{i}] ERR {type(e).__name__}: {str(e)[:90]}")

print(f"\nRLS applied: {ok} ok, {err} errors, {len(stmts)} statements.")
