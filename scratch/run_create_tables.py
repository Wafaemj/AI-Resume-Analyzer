import sys
import os

# Add current directory to path so we can import app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import create_engine
from app.db.session import Base
from app.db import models  # noqa: F401

def create_tables():
    # Use host port 5434 which maps to postgres:5432 container
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    try:
        engine = create_engine(db_url)
        print("Recreating database tables...")
        Base.metadata.create_all(bind=engine)
        print("Successfully created all tables in PostgreSQL!")
    except Exception as e:
        print(f"Error creating tables: {e}")

if __name__ == "__main__":
    create_tables()
