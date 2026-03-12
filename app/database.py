import mysql.connector
from mysql.connector import errorcode
from .config import Config

def get_db_connection():
    """MySQL 데이터베이스 연결을 반환하는 헬퍼 함수"""
    try:
        conn = mysql.connector.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_DATABASE,
            use_pure=True
        )
        return conn
    except mysql.connector.Error as err:
        print(f"MySQL 연결 오류: {err}")
        if err.errno == errorcode.ER_ACCESS_DENIED_ERROR:
            return "접속 거부: 사용자 이름이나 비밀번호가 잘못되었습니다."
        elif err.errno == errorcode.ER_BAD_DB_ERROR:
            return "데이터베이스가 존재하지 않습니다."
        else:
            return f"알 수 없는 DB 오류: {err}"
