import mysql.connector
from datetime import datetime, timedelta
from app.config import Config

def seed_data():
    conn = mysql.connector.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_DATABASE,
        use_pure=True
    )
    cursor = conn.cursor()

    # Create dummy user if not exists (for user_id = 1)
    try:
        cursor.execute(f"INSERT IGNORE INTO {Config.USER_TABLE} (id, username, password_hash, full_name) VALUES (1, 'testuser', 'dummyhash', 'Test User')")
        conn.commit()
    except Exception as e:
        print(f"Error creating dummy user: {e}")

    # Mock Data for plu_products (10 items)
    products = [
        ('MOCK001', '사과(부사)', '과일', '사과'),
        ('MOCK002', '바나나', '과일', '열대과일'),
        ('MOCK003', '양파', '채소', '뿌리채소'),
        ('MOCK004', '대파', '채소', '잎채소'),
        ('MOCK005', '깐마늘', '채소', '뿌리채소'),
        ('MOCK006', '우유 900ml', '유제품', '우유'),
        ('MOCK007', '계란(특란) 30구', '축산', '계란'),
        ('MOCK008', '돼지고기 삼겹살 500g', '축산', '돼지고기'),
        ('MOCK009', '두부 300g', '가공식품', '두부류'),
        ('MOCK010', '콩나물', '채소', '나물류')
    ]

    # Insert into plu_products
    insert_product_query = f"""
    INSERT IGNORE INTO {Config.PRODUCT_MASTER_TABLE} (`PLU코드`, `상품명`, `대분류`, `중분류`)
    VALUES (%s, %s, %s, %s)
    """
    
    cursor.executemany(insert_product_query, products)
    print(f"Inserted/Verified {cursor.rowcount} products.")

    # Mock Data for plu_expiry_info (10 items)
    today = datetime.now()
    expiry_data = [
        ('MOCK001', (today + timedelta(days=14)).strftime('%Y-%m-%d'), 1),
        ('MOCK002', (today + timedelta(days=3)).strftime('%Y-%m-%d'), 1),
        ('MOCK003', (today + timedelta(days=21)).strftime('%Y-%m-%d'), 1),
        ('MOCK004', (today + timedelta(days=7)).strftime('%Y-%m-%d'), 1),
        ('MOCK005', (today + timedelta(days=30)).strftime('%Y-%m-%d'), 1),
        ('MOCK006', (today + timedelta(days=5)).strftime('%Y-%m-%d'), 1),
        ('MOCK007', (today + timedelta(days=15)).strftime('%Y-%m-%d'), 1),
        ('MOCK008', (today + timedelta(days=2)).strftime('%Y-%m-%d'), 1),
        ('MOCK009', (today + timedelta(days=4)).strftime('%Y-%m-%d'), 1),
        ('MOCK010', (today + timedelta(days=3)).strftime('%Y-%m-%d'), 1)
    ]

    insert_expiry_query = f"""
    INSERT INTO {Config.EXPIRY_INFO_TABLE} (`PLU코드`, `유통기한`, `등록일`, `user_id`)
    VALUES (%s, %s, NOW(), %s)
    """

    cursor.executemany(insert_expiry_query, expiry_data)
    print(f"Inserted {cursor.rowcount} inventory items for user_id=1.")

    conn.commit()
    cursor.close()
    conn.close()
    print("Mock data seeded successfully!")

if __name__ == "__main__":
    seed_data()
