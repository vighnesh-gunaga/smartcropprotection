"""
Reusable Test Database Connectivity Verification Script
Executes 'SELECT current_database();' and verifies active test database connection.
"""
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import create_engine, text
from app.db.database import DATABASE_URL

TEST_DB_NAME = "smart_crop_protection_test"
TEST_DATABASE_URL = DATABASE_URL.set(database=TEST_DB_NAME)


def main():
    print("=" * 60)
    print(" Smart Crop Protection System - Test DB Connectivity Check")
    print("=" * 60)
    
    try:
        engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
        with engine.connect() as conn:
            current_db = conn.execute(text("SELECT current_database();")).scalar()
            tables = [row[0] for row in conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name;")
            ).fetchall()]

            if current_db != TEST_DB_NAME:
                print(f"[FAILURE] Connected database is '{current_db}', expected '{TEST_DB_NAME}'!")
                return 1

            print("[SUCCESS] Test Database connected successfully!")
            print(f"  - Database Name : {current_db}")
            print(f"  - Target DB Verified: {TEST_DB_NAME}")
            print(f"  - Public Tables : {tables}")
            print("=" * 60)
            return 0
    except Exception as e:
        print("[FAILURE] Failed to connect to test database:")
        print(f"  - Error Detail: {e}")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
