import os
import sys
from app import create_app
from app.config import Config
import pymysql

app = create_app()

def check_recipe_image():
    with app.app_context():
        conn = pymysql.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            db=Config.DB_DATABASE,
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        try:
            with conn.cursor() as cursor:
                # Search for the recipe title seen in the screenshot
                # Using the actual table name from Config
                table_name = Config.RECIPE_TABLE
                print(f"Querying table: {table_name}")
                
                sql = f"SELECT recipe_title, recipe_image_url FROM {table_name} WHERE recipe_title LIKE '%차돌박이 된장찌개 레시피%'"
                cursor.execute(sql)
                results = cursor.fetchall()
                print(f"Found {len(results)} results.")
                for r in results:
                    print(f"Title: {r['recipe_title']}")
                    print(f"Image URL: '{r['recipe_image_url']}'")
                    print("-" * 20)
        finally:
            conn.close()

if __name__ == "__main__":
    check_recipe_image()
