"""
Reusable Database Connectivity Verification Script
Executes 'SELECT current_database();' and verifies active PostgreSQL connection.
"""
import sys
from pathlib import Path

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.db.database import test_db_connection


def main():
    print("=" * 60)
    print(" Smart Crop Protection System - Database Connectivity Test")
    print("=" * 60)
    
    result = test_db_connection()
    
    if result.get("connected"):
        print("[SUCCESS] Database connected successfully!")
        print(f"  - Database Name : {result['database']}")
        print(f"  - Driver / Dialect: {result['driver']}")
        print(f"  - Host & Port   : {result['host']}:{result['port']}")
        print(f"  - Username      : {result['user']}")
        print("  - Target DB Verified: smart_crop_protection")
        print("=" * 60)
        return 0
    else:
        print("[FAILURE] Failed to connect to database:")
        print(f"  - Target Database: {result.get('expected_database')}")
        print(f"  - Error Detail   : {result.get('error')}")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
