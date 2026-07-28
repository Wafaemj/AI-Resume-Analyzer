import sqlalchemy
from sqlalchemy import inspect

def check_schema():
    db_url = "postgresql+psycopg2://mercure:mercure123@localhost:5434/mercure_cv"
    try:
        engine = sqlalchemy.create_engine(db_url)
        inspector = inspect(engine)
        columns = inspector.get_columns("candidate_records")
        print("Columns in candidate_records table:")
        for col in columns:
            print(f"- {col['name']}: {col['type']}")
    except Exception as e:
        print(f"Error connecting to DB: {e}")

if __name__ == "__main__":
    check_schema()
