
import unittest

from sqlalchemy import text

from database.connection import engine, SessionLocal


class DatabaseConnectionTests(unittest.TestCase):

    def test_01_database_connection(self):
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT 1")
            ).scalar_one()

            self.assertEqual(result, 1)

    def test_02_database_name(self):
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()

            self.assertEqual(result, "rag_system")

    def test_03_database_user(self):
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT current_user")
            ).scalar_one()

            self.assertEqual(result, "rag_user")

    def test_04_database_privileges(self):
        with engine.connect() as connection:
            result = connection.execute(
                text("""
                    SELECT
                        rolsuper,
                        rolcreatedb,
                        rolcreaterole
                    FROM pg_roles
                    WHERE rolname = current_user
                """)
            ).one()

            self.assertFalse(result.rolsuper)
            self.assertFalse(result.rolcreatedb)
            self.assertFalse(result.rolcreaterole)

    def test_05_database_session(self):
        with SessionLocal() as session:
            result = session.execute(
                text("SELECT 1")
            ).scalar_one()

            self.assertEqual(result, 1)

    def test_06_database_encoding(self):
        with engine.connect() as connection:
            result = connection.execute(
                text("SHOW server_encoding")
            ).scalar_one()

            self.assertEqual(result, "UTF8")

    @classmethod
    def tearDownClass(cls):
        engine.dispose()


if __name__ == "__main__":
    unittest.main(verbosity=2)
