
from sqlalchemy import inspect

from database.connection import Base, engine
from database import models


def initialize_database():
    Base.metadata.create_all(bind=engine)


def verify_tables():
    inspector = inspect(engine)
    tables = inspector.get_table_names()

    expected_tables = {
        "chat_sessions",
        "chat_messages",
        "message_sources",
    }

    print("\nDATABASE TABLE VERIFICATION")
    print("=" * 45)

    for table in sorted(expected_tables):
        if table in tables:
            print(f"{table}: CREATED")
        else:
            print(f"{table}: MISSING")

    missing_tables = expected_tables - set(tables)

    if missing_tables:
        raise RuntimeError(
            f"Missing tables: {missing_tables}"
        )

    print("\nAll required database tables exist.")


if __name__ == "__main__":
    try:
        print("Initializing PostgreSQL database...")

        initialize_database()
        verify_tables()

        print("\nDatabase initialization successful.")

    finally:
        engine.dispose()
