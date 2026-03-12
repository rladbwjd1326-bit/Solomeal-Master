from app.database import get_db_connection
from app.config import Config

def add_indexes():
    conn = get_db_connection()
    if isinstance(conn, str):
        print(f"DB Error: {conn}")
        return

    cursor = conn.cursor()
    
    # 1. Add Index to plu_expiry_info (expiryDate) for sorting
    print(f"Adding index to {Config.EXPIRY_INFO_TABLE} (유통기한)...")
    try:
        cursor.execute(f"CREATE INDEX idx_expiry_date ON {Config.EXPIRY_INFO_TABLE} (유통기한)")
        print("Success: idx_expiry_date created.")
    except Exception as e:
        print(f"Skipped/Error: {e}")

    # 2. Add Index to plu_recipes (recipe_title) for searching (limitations apply with LIKE %...%)
    print(f"Adding index to {Config.RECIPE_TABLE} (recipe_title)...")
    try:
        cursor.execute(f"CREATE INDEX idx_recipe_title ON {Config.RECIPE_TABLE} (recipe_title)")
        print("Success: idx_recipe_title created.")
    except Exception as e:
        print(f"Skipped/Error: {e}")

    conn.close()

if __name__ == "__main__":
    add_indexes()
