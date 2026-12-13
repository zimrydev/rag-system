from sqlalchemy import inspect, text

from database.connection import engine


def migrate():
    """
    Add response_type to the existing chat_messages table.
    Safe to run repeatedly.
    """

    with engine.begin() as connection:

        inspector = inspect(connection)

        if not inspector.has_table("chat_messages"):
            raise RuntimeError(
                "chat_messages table does not exist. " "Initialize the database first."
            )

        columns = {column["name"] for column in inspector.get_columns("chat_messages")}

        if "response_type" not in columns:

            connection.execute(text("""
                ALTER TABLE chat_messages
                ADD COLUMN response_type VARCHAR(20)
            """))

            print("response_type column added.")

        else:
            print("response_type column already exists.")

        constraints = {
            constraint["name"]
            for constraint in inspect(connection).get_check_constraints("chat_messages")
        }

        if "check_message_response_type" not in constraints:

            connection.execute(text("""
                ALTER TABLE chat_messages
                ADD CONSTRAINT check_message_response_type
                CHECK (
                    response_type IS NULL
                    OR (
                        role = 'assistant'
                        AND response_type IN (
                            'general',
                            'knowledge'
                        )
                    )
                )
            """))

            print("Response type constraint added.")

        else:
            print("Response type constraint already exists.")

    print("Database migration completed successfully.")


if __name__ == "__main__":
    try:
        migrate()
    finally:
        engine.dispose()
