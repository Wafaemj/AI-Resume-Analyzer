import os
from sqlalchemy import create_engine, text

DATABASE_URL = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
engine = create_engine(DATABASE_URL)

with engine.connect() as conn:
    print("--- ACTIVE SESSIONS ---")
    res = conn.execute(text("SELECT pid, state, query, wait_event_type, wait_event FROM pg_stat_activity WHERE state IS NOT NULL"))
    for row in res:
        print(row)
