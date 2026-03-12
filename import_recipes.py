import csv
import mysql.connector
from app.config import Config

def import_recipes_from_csv(csv_path):
    conn = mysql.connector.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_DATABASE,
        use_pure=True
    )
    cursor = conn.cursor()

    # Disable foreign key checks temporarily if needed, though usually not required if PLU exists or not strictly enforced
    # cursor.execute("SET FOREIGN_KEY_CHECKS=0;")

    insert_query = f"""
    INSERT INTO {Config.RECIPE_TABLE} (`PLU코드`, `recipe_title`, `recipe_url`, `recipe_image_url`, `tag_id`)
    VALUES (%s, %s, %s, %s, %s)
    """

    batch_size = 1000
    batch_data = []
    total_inserted = 0

    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # 'PLU코드,요리명,레시피_URL,이미지_URL,tag_id'
                plu_code = row.get('PLU코드')
                title = row.get('요리명')
                url = row.get('레시피_URL')
                image_url = row.get('이미지_URL')
                
                # Handle empty tag_id
                tag_id_raw = row.get('tag_id')
                tag_id = int(tag_id_raw) if tag_id_raw and tag_id_raw.isdigit() else 1
                
                batch_data.append((plu_code, title, url, image_url, tag_id))

                if len(batch_data) >= batch_size:
                    cursor.executemany(insert_query, batch_data)
                    conn.commit()
                    total_inserted += len(batch_data)
                    batch_data = []
                    print(f"Inserted {total_inserted} rows...")
            
            # Insert remaining
            if batch_data:
                cursor.executemany(insert_query, batch_data)
                conn.commit()
                total_inserted += len(batch_data)
                print(f"Inserted {total_inserted} rows total.")

    except Exception as e:
        print(f"Error during import: {e}")
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    csv_file_path = r"c:\smart_fridge_project-main (1)\smart_fridge_project-main\test\혼밥_레시피.csv"
    import_recipes_from_csv(csv_file_path)
