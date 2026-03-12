from app.database import get_db_connection
from app.config import Config
import sys

def check_indexes():
    conn = get_db_connection()
    if isinstance(conn, str):
        with open("index_report.txt", "w", encoding="utf-8") as f:
            f.write(conn)
        return

    cursor = conn.cursor(dictionary=True)
    tables = [
        Config.PRODUCT_MASTER_TABLE,
        Config.EXPIRY_INFO_TABLE,
        Config.RECIPE_TABLE,
        Config.USER_TABLE,
        Config.WEATHER_TAGS_TABLE,
        Config.FAVORITES_TABLE,
        Config.REVIEW_TABLE
    ]

    with open("index_report.txt", "w", encoding="utf-8") as f:
        f.write("=== Checking Indexes ===\n")
        for table in tables:
            f.write(f"\nTable: {table}\n")
            try:
                cursor.execute(f"SHOW INDEX FROM {table}")
                indexes = cursor.fetchall()
                if not indexes:
                    f.write("  No indexes found!\n")
                else:
                    for idx in indexes:
                        f.write(f"  Key_name: {idx['Key_name']}, Column_name: {idx['Column_name']}, Non_unique: {idx['Non_unique']}\n")
            except Exception as e:
                f.write(f"  Error checking table {table}: {e}\n")

    conn.close()

if __name__ == "__main__":
    check_indexes()
