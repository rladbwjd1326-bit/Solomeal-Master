from app.database import get_db_connection
from app.config import Config

def init_ai_tables():
    print("Database Initialization Started (AI Integration)...")
    conn = get_db_connection()
    if isinstance(conn, str):
        print(f"Connection Failed: {conn}")
        return

    try:
        cursor = conn.cursor()
        
        # Unclassified Items Table
        table_schema = """
        CREATE TABLE IF NOT EXISTS unclassified_inventory (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            raw_text TEXT NULL,
            ai_source VARCHAR(20) DEFAULT 'PHOTO',
            status VARCHAR(20) DEFAULT 'PENDING',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES plu_users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """
        
        cursor.execute(table_schema)
        print("✅ Table 'unclassified_inventory' created or checked.")
        
        conn.commit()
        print("🎉 AI Database Initialization Completed Successfully.")
        
    except Exception as e:
        print(f"❌ Error during initialization: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    init_ai_tables()
