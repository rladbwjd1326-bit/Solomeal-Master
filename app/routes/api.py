from flask import Blueprint, request, jsonify, current_app
import json
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image
from pyzbar.pyzbar import decode as decode_barcode 
import requests 
from requests.exceptions import RequestException
import re
import jwt
from datetime import datetime, timedelta, timezone

from ..database import get_db_connection
from ..utils import get_user_id_from_token
from ..config import Config
from ..services.ai_client import GeminiClient
from ..services.plu_matcher import PLUMatchingEngine

bp = Blueprint('api', __name__)

# =============================================================
# API 라우트 설정
# =============================================================

# ⭐️ 수정됨: 사용자 회원가입 API (username, full_name 추가) ⭐️
@bp.route('/api/register', methods=['POST'])
def register_user():
    data = request.json
    username = data.get('id') 
    password = data.get('password')
    full_name = data.get('full_name') 
    
    if not all([username, password, full_name]):
        return jsonify({"error": "아이디, 비밀번호, 성명을 모두 입력해주세요."}), 400

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"error": f"데이터베이스 연결 오류: {conn}"}), 500

    try:
        cursor = conn.cursor()
        
        # 아이디 중복 확인
        check_query = f"SELECT username FROM {Config.USER_TABLE} WHERE username = %s"
        cursor.execute(check_query, (username,))
        if cursor.fetchone():
            return jsonify({"error": "이미 존재하는 아이디입니다."}), 409
            
        
        # 사용자 등록 (username, password_hash, full_name 저장)
        insert_query = f"""
        INSERT INTO {Config.USER_TABLE} (`username`, `password_hash`, `full_name`)
        VALUES (%s, %s, %s)
        """
        # 비밀번호 해시 처리 (Werkzeug Security)
        hashed_pw = generate_password_hash(password)
        cursor.execute(insert_query, (username, hashed_pw, full_name)) 

        conn.commit() 

        return jsonify({"message": f"사용자 '{username}'님의 회원가입이 성공적으로 완료되었습니다."}), 201

    except Exception as err:
        conn.rollback() 
        print(f"MySQL 트랜잭션 오류 (회원가입): {err}")
        return jsonify({"error": f"데이터베이스 오류: {str(err)}"}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

@bp.route('/api/login', methods=['POST'])
def login_user():
    data = request.json
    username = data.get('id') 
    password = data.get('password')
    
    if not all([username, password]):
        return jsonify({"error": "아이디와 비밀번호를 모두 입력해주세요."}), 400

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"error": f"데이터베이스 연결 오류: {conn}"}), 500

    try:
        cursor = conn.cursor(dictionary=True) 
        
        # 1. 아이디로 사용자 조회 (비밀번호는 앱 레벨에서 검증)
        query = f"""
            SELECT id, username, full_name, password_hash FROM {Config.USER_TABLE} 
            WHERE username = %s 
        """
        cursor.execute(query, (username,))
        user = cursor.fetchone()

        if user:
            # 1. 해시 검증 시도
            password_valid = False
            try:
                if check_password_hash(user['password_hash'], password):
                    password_valid = True
            except Exception:
                pass
            
            # 2. 해시 검증 실패 시, 레거시 평문 비밀번호 비교 (마이그레이션용)
            if not password_valid and user['password_hash'] == password:
                password_valid = True
                
            if password_valid:
                # 🚨🚨🚨 토큰 생성 로직 추가 🚨🚨🚨
                user_id = user['id']
                current_time = datetime.now(timezone.utc)

                expiry_time = current_time + timedelta(hours=1) 
                payload = {
                    'user_id': user_id,  # 인증된 사용자의 고유 ID (DB에서 가져온 값)
                    'exp': int(expiry_time.timestamp()),
                    'iat': int(current_time.timestamp())
                }

                # 토큰 생성
                try:
                    jwt_token = jwt.encode(payload, Config.JWT_SECRET_KEY, algorithm='HS256')
                except Exception as e:
                    print(f"JWT 토큰 생성 오류: {e}")
                    return jsonify({"error": "토큰 생성 실패"}), 500

                # ⭐️ 로그인 성공 처리 ⭐️
                return jsonify({
                    "token": jwt_token,
                    "message": "로그인 성공", 
                    "user_id": user['id'], 
                    "username": user['username'], 
                    "full_name": user['full_name']
                }), 200
            else:
                # 사용자 없음 또는 비밀번호 불일치
                return jsonify({"error": "아이디 또는 비밀번호가 올바르지 않습니다."}), 401
        else:
            # 사용자 없음 또는 비밀번호 불일치
            return jsonify({"error": "아이디 또는 비밀번호가 올바르지 않습니다."}), 401 

    except Exception as e:
        print(f"로그인 처리 중 오류: {e}")
        return jsonify({"error": "로그인 서버 오류"}), 500 
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()


# 1. 바코드 인식 API
@bp.route('/api/recognize-barcode', methods=['POST'])
def recognize_barcode():
    if 'image' not in request.files:
        return jsonify({"error": "이미지 파일이 첨부되지 않았습니다."}), 400
    
    file = request.files['image']
    if file.filename == '':
        return jsonify({"error": "파일을 선택하지 않았습니다."}), 400
    
    try:
        img = Image.open(file.stream)
        
        # ⭐️ 성능 개선 핵심: 이미지 크기 조정 (최대 1024 픽셀로 줄여 처리 속도 개선) ⭐️
        MAX_SIZE = (1024, 1024) 
        if img.width > MAX_SIZE[0] or img.height > MAX_SIZE[1]:
            # 비율을 유지하며 크기를 줄임
            img.thumbnail(MAX_SIZE, Image.Resampling.LANCZOS)
        # -------------------------------------------------------------
        
        # 크기가 줄어든 이미지로 바코드 디코딩을 시도
        decoded_objects = decode_barcode(img) 
        
        if decoded_objects:
            # 인식 성공 시, 바코드 데이터 반환
            barcode_data = decoded_objects[0].data.decode('utf-8')
            return jsonify({"pluCode": barcode_data})
        else:
            return jsonify({"error": "이미지에서 바코드를 인식할 수 없습니다. 이미지를 잘 보이도록 다시 찍어주세요."}), 404
            
    except Exception as e:
        print(f"바코드 인식 중 오류 발생: {e}")
        return jsonify({"error": f"이미지 처리 중 예상치 못한 오류 발생: {str(e)}"}), 500

# 2. MySQL에서 상품 정보 조회 API
@bp.route('/api/search-plu', methods=['POST'])
def search_plu():
    plu = request.json.get('plu')
    if not plu:
        return jsonify({"error": "PLU 코드가 누락되었습니다."}), 400

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"error": f"데이터베이스 연결 오류: {conn}"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        
        query = f"""
        SELECT `상품명`, `대분류`, `중분류` 
        FROM {Config.PRODUCT_MASTER_TABLE} 
        WHERE `PLU코드` = %s
        """
        cursor.execute(query, (plu,))
        product_info = cursor.fetchone()

        if product_info:
            return jsonify({
                "productName": product_info.get('상품명'), 
                "majorCategory": product_info.get('대분류'),
                "minorCategory": product_info.get('중분류')
            })
        else:
            return jsonify({"error": "등록되지 않은 상품입니다."}), 404

    except Exception as err:
        print(f"MySQL 쿼리 오류: {err}")
        return jsonify({"error": f"데이터베이스 조회 중 오류 발생: {str(err)}"}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

# 3. MySQL에 재고 정보 등록 API
@bp.route('/api/register-inventory', methods=['POST'])
def register_inventory():
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"error": "인증 토큰이 필요합니다."}), 401
    
    try:
        user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"error": "유효하지 않은 인증 토큰입니다."}), 401

    data = request.json
    pluCode = data.get('pluCode')
    productName = data.get('productName')
    majorCategory = data.get('majorCategory')
    minorCategory = data.get('minorCategory')
    expiryDate = data.get('expiryDate')
    
    if not all([pluCode, productName, majorCategory, expiryDate]):
        return jsonify({"error": "필수 정보(바코드, 상품명, 대분류, 유통기한)가 누락되었습니다."}), 400

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"error": f"데이터베이스 연결 오류: {conn}"}), 500

    try:
        cursor = conn.cursor()

        # 1. 상품 마스터 테이블 (plu_products)에 등록/업데이트
        master_query = f"""
        INSERT INTO {Config.PRODUCT_MASTER_TABLE} (`PLU코드`, `상품명`, `대분류`, `중분류`)
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE 
            `상품명` = VALUES(`상품명`), 
            `대분류` = VALUES(`대분류`),
            `중분류` = VALUES(`중분류`)
        """
        cursor.execute(master_query, (pluCode, productName, majorCategory, minorCategory)) 

        # 2. 유통기한 정보 테이블 (plu_expiry_info)에 새 재고 등록 (user_id 포함)
        expiry_query = f"""
        INSERT INTO {Config.EXPIRY_INFO_TABLE} (`PLU코드`, `유통기한`, `등록일`, `user_id`)
        VALUES (%s, %s, NOW(), %s)
        """
        cursor.execute(expiry_query, (pluCode, expiryDate, user_id))

        conn.commit() 

        return jsonify({"message": f"상품 '{productName}'이 MySQL에 성공적으로 등록되었습니다."}), 200

    except Exception as err:
        conn.rollback() 
        print(f"MySQL 트랜잭션 오류: {err}")
        return jsonify({"error": f"데이터베이스 저장 중 오류 발생: {str(err)}"}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()



# 4. 재고 목록 조회 API
@bp.route('/api/get-inventory', methods=['GET'])
def get_inventory():
    # ⭐️ 인증 추가: 토큰에서 user_id 추출
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"error": "인증 토큰이 필요합니다."}), 401
    
    try:
        user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"error": "유효하지 않은 인증 토큰입니다."}), 401

    conn = get_db_connection()
    if isinstance(conn, str):
        print(f"DB 연결 오류: {conn}")
        return jsonify({"error": f"데이터베이스 연결 오류: {conn}"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        
        # ⭐️ 최적화: user_id로 필터링하여 해당 사용자의 재고만 조회
        query = f"""
        SELECT 
            T1.id AS inventoryId, 
            T1.PLU코드 AS pluCode, 
            DATE_FORMAT(T1.유통기한, '%Y-%m-%d') AS expiryDate,
            T2.상품명 AS productName,
            T2.대분류 AS majorCategory,
            T2.중분류 AS minorCategory
        FROM {Config.EXPIRY_INFO_TABLE} T1
        LEFT JOIN {Config.PRODUCT_MASTER_TABLE} T2 ON T1.PLU코드 = T2.PLU코드
        WHERE T1.user_id = %s
        ORDER BY T1.유통기한 ASC
        """
        cursor.execute(query, (user_id,))
        inventory_list = cursor.fetchall()
        
        return jsonify({"inventory": inventory_list})

    except Exception as err:
        print(f"MySQL 쿼리 오류: {err}")
        return jsonify({"error": f"데이터베이스 조회 중 오류 발생: {str(err)}"}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

# 5. DB 레시피 조회 API
@bp.route('/api/search-recipes', methods=['POST'])
def search_recipes():
    plu_code = request.json.get('pluCode')
    
    if not plu_code:
        return jsonify({"error": "검색할 PLU 코드가 누락되었습니다."}), 400

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"error": f"데이터베이스 연결 오류: {conn}"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        
        query = f"""
        SELECT recipe_title AS title, recipe_url AS link, recipe_image_url AS image
        FROM {Config.RECIPE_TABLE}
        WHERE PLU코드 = %s AND recipe_image_url IS NOT NULL AND recipe_image_url != '' AND recipe_image_url NOT LIKE '%%icon_vod.png%%'
        ORDER BY id ASC
        """
        cursor.execute(query, (plu_code,))
        recipes = cursor.fetchall()
        
        if not recipes:
             return jsonify({"error": f"PLU코드 '{plu_code}'에 대한 레시피를 찾을 수 없습니다. DB에 레시피를 등록해주세요."}), 404

        return jsonify({"recipes": recipes}), 200

    except Exception as e:
        print(f"레시피 검색 중 예상치 못한 오류: {e}")
        return jsonify({"error": f"레시피 검색 중 오류 발생: {str(e)}"}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

# 6. 재고 삭제 API
@bp.route('/api/delete-inventory/<int:inventory_id>', methods=['DELETE'])
def delete_inventory(inventory_id):
    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"error": f"데이터베이스 연결 오류: {conn}"}), 500

    try:
        cursor = conn.cursor()
        
        query = f"DELETE FROM {Config.EXPIRY_INFO_TABLE} WHERE id = %s"
        cursor.execute(query, (inventory_id,))

        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({"error": "해당 ID의 재고 항목을 찾을 수 없습니다."}), 404

        conn.commit()
        return jsonify({"message": f"재고 ID {inventory_id} 항목이 성공적으로 삭제되었습니다."}), 200

    except Exception as err:
        conn.rollback()
        print(f"MySQL 삭제 오류: {err}")
        return jsonify({"error": f"데이터베이스 삭제 중 오류 발생: {str(err)}"}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

# Simple in-memory cache
WEATHER_CACHE = {
    'last_updated': None,
    'data': None
}

# 7. 날씨별 레시피 추천 API
@bp.route('/api/weather_recipes', methods=['GET'])
def get_weather_recipes():
    # 1. DB 연결
    conn = get_db_connection()
    if not conn or isinstance(conn, str):
        error_message = conn if isinstance(conn, str) else "데이터베이스 연결에 실패했습니다. DB 설정을 확인하세요."
        print(f"[ERROR] DB 연결 실패: {error_message}")
        return jsonify({
            "weather": "DB 연결 오류",
            "recipes": [],
            "icon": "❌",
            "message": error_message
        }), 500

    try:
        cursor = conn.cursor(dictionary=True) 

        # Cache Check (30 min)
        current_time = datetime.now()
        if WEATHER_CACHE['data'] and WEATHER_CACHE['last_updated']:
             if (current_time - WEATHER_CACHE['last_updated']).total_seconds() < 1800:
                 # Use cached data if valid
                 cached = WEATHER_CACHE['data']
                 # But we might need fresh random recipes?
                 # Let's re-query recipes for variety even if weather is cached.
                 
                 # 6️⃣ 날씨 태그 Reuse from cache
                 tag_query = f"""
                    SELECT tag_id, tag_name, icon_emoji
                    FROM {Config.WEATHER_TAGS_TABLE}
                    WHERE min_temp <= %s AND max_temp >= %s
                    LIMIT 1;
                 """
                 # Actually, let's just reuse the full response structure but re-fetch recipes?
                 # Re-fetching recipes is better for UX.
                 
                 ta_avg = cached['avg_temp']
                 rn_day = cached['rain']
             else:
                 # Cache expired
                 pass
        
        # If no cache or expired, fetch KMA
        ta_avg = 0.0
        rn_day = 0.0
        
        should_fetch_kma = True
        if WEATHER_CACHE['data'] and WEATHER_CACHE['last_updated'] and (current_time - WEATHER_CACHE['last_updated']).total_seconds() < 1800:
            should_fetch_kma = False
            ta_avg = WEATHER_CACHE['data']['avg_temp']
            rn_day = WEATHER_CACHE['data']['rain']

        if should_fetch_kma:
            try:
                # 1️⃣ 기상청 API 요청
                kma_params = {
                    'tm': datetime.now().strftime('%Y%m%d'),
                    'stn': Config.STN_ID,
                    'authKey': Config.KMA_AUTH_KEY,
                    'help': '0',
                    'disp': '0'
                }
                # ⭐️ Timeout Reduced to 5s
                kma_response = requests.get(Config.KMA_API_URL, params=kma_params, timeout=5)
                kma_response.raise_for_status()

                # 2️⃣ 디코딩 (EUC-KR → UTF-8 fallback)
                try:
                    decoded = kma_response.content.decode('euc-kr')
                except UnicodeDecodeError:
                    decoded = kma_response.text
                data_lines = decoded.splitlines()

                # 3️⃣ 유효한 데이터 라인 추출
                data_row_line = None
                for line in data_lines:
                    line = line.strip()
                    # 데이터 라인의 시작이 8자리 숫자인지 (날짜 필드) 확인
                    if not line.startswith('#') and len(line) >= 8 and line[:8].isdigit():
                        # STN_ID 확인 로직 추가
                        parts = re.sub(r'\s+', ' ', line).split(' ')
                        if len(parts) > 1 and parts[1] == Config.STN_ID:
                            data_row_line = line
                            break

                if data_row_line is None:
                    print("KMA API Date Row not found, using default 0.0")
                    # Fallback values
                    ta_avg = 0.0
                    rn_day = 0.0
                else:
                    # 4️⃣ 공백 정리 후 필드 분리
                    normalized_line = re.sub(r'\s+', ' ', data_row_line).strip()
                    data_fields = normalized_line.split(' ')
                    
                    # 인덱스 확인 (KMA API 일자료 기준)
                    TA_AVG_IDX = 11
                    RN_DAY_IDX = 19
                    
                    def parse_value(value):
                        if value in ('-9', '-9.0', '-99', '-99.0', ''):
                            return 0.0
                        try:
                            return float(value)
                        except ValueError:
                            return 0.0

                    if len(data_fields) > TA_AVG_IDX:
                        ta_avg = parse_value(data_fields[TA_AVG_IDX])
                    if len(data_fields) > RN_DAY_IDX:
                        rn_day = parse_value(data_fields[RN_DAY_IDX])
                
                # Update Cache
                WEATHER_CACHE['last_updated'] = current_time
                WEATHER_CACHE['data'] = {'avg_temp': ta_avg, 'rain': rn_day}
                
            except Exception as e:
                print(f"KMA API Error: {e}")
                # Fallback to cached if available (even if expired) or default
                if WEATHER_CACHE['data']:
                    ta_avg = WEATHER_CACHE['data']['avg_temp']
                    rn_day = WEATHER_CACHE['data']['rain']
                else:
                    ta_avg = 15.0 # Default decent weather
                    rn_day = 0.0
        
        # 6️⃣ 날씨 태그 조회
        tag_query = f"""
            SELECT tag_id, tag_name, icon_emoji
            FROM {Config.WEATHER_TAGS_TABLE}
            WHERE (min_temp IS NULL OR min_temp <= %s)
              AND (max_temp IS NULL OR max_temp >= %s)
              AND (min_rain IS NULL OR min_rain <= %s)
              AND (max_rain IS NULL OR max_rain >= %s)
            LIMIT 1;
        """
        cursor.execute(tag_query, (ta_avg, ta_avg, rn_day, rn_day))
        tag = cursor.fetchone()

        if not tag:
             # Default fallback tag
             tag = {'tag_id': 1, 'tag_name': '맑음', 'icon_emoji': '☀️'}
             # Or handle properly

        # 7️⃣ 해당 태그의 레시피 불러오기 (성능 최적화: 랜덤 10개만 조회, 이미지 있는 것만, VOD 아이콘 제외)
        cursor.execute(f"""
            SELECT id, recipe_title AS title, recipe_url AS link, recipe_image_url AS image
            FROM {Config.RECIPE_TABLE}
            WHERE tag_id = %s AND recipe_image_url IS NOT NULL AND recipe_image_url != '' AND recipe_image_url NOT LIKE '%%icon_vod.png%%'
            ORDER BY RAND()
            LIMIT 10
        """, (tag['tag_id'],))
        recipes = cursor.fetchall()

        # 8️⃣ 정상 응답
        return jsonify({
            "weather": tag['tag_name'],
            "recipes": recipes,
            "icon": tag.get('icon_emoji', '🌤️'),
            "message": f"오늘의 날씨 ({tag['tag_name']}) 맞춤 레시피를 추천합니다.",
            "debug": {"avg_temp": ta_avg, "rain": rn_day, "cached": not should_fetch_kma}
        }), 200

    except Exception as e:
        print(f"[ERROR] 알 수 없는 오류: {e}")
        return jsonify({
            "weather": "서버 오류",
            "recipes": [],
            "icon": "💥",
            "message": f"예상치 못한 서버 오류: {e}",
            "debug": {"error": str(e)}
        }), 500
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

@bp.route('/api/recipes', methods=['GET'])
def get_all_recipes():
    """DB에서 레시피 목록, 평점, 즐겨찾기 상태를 가져와 반환합니다. (검색 기능 추가)"""
    
    keyword = request.args.get('keyword', '').strip()

    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    user_id = None
    
    if token:
        try:
            user_id = get_user_id_from_token(token)
        except Exception:
            pass 

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"message": f"데이터베이스 연결 오류: {conn}"}), 500
        
    try:
        cursor = conn.cursor(dictionary=True) 
        
        where_condition = ""
        query_params = [user_id if user_id is not None else 0] # 첫 번째 파라미터는 user_id

        # 이미지 필터링 조건 추가
        base_clause = "WHERE r.recipe_image_url IS NOT NULL AND r.recipe_image_url != '' AND r.recipe_image_url NOT LIKE '%%icon_vod.png%%'"

        if keyword:
            where_condition = f"{base_clause} AND r.recipe_title LIKE %s" 
            query_params.append(f"%{keyword}%")
        else:
            where_condition = base_clause
            
        # ⭐️ 최적화: 페이지네이션 또는 LIMIT 추가 (전체 조회 시 상위 50개만)
        limit_clause = "LIMIT 50" if not keyword else "LIMIT 100"

        query = f"""
            SELECT 
                r.id, 
                r.recipe_title, 
                r.recipe_image_url, 
                COALESCE(CAST(AVG(rev.rating) AS DECIMAL(10, 2)), 0.0) AS avg_rating,
                COUNT(rev.review_id) AS review_count,
                CASE WHEN uf.user_id IS NOT NULL THEN TRUE ELSE FALSE END AS is_favorited
            FROM {Config.RECIPE_TABLE} r
            LEFT JOIN recipe_reviews rev ON r.id = rev.recipe_id
            LEFT JOIN {Config.FAVORITES_TABLE} uf ON r.id = uf.recipe_id AND uf.user_id = %s
            {where_condition} 
            GROUP BY r.id
            ORDER BY r.id ASC
            {limit_clause};
        """

        final_params = [user_id if user_id is not None else 0] 
        if keyword:
            final_params.append(f"%{keyword}%")
            
        cursor.execute(query, tuple(final_params)) 
        
        recipes = cursor.fetchall()
        
        for recipe in recipes:
            recipe['is_favorited'] = 1 if recipe['is_favorited'] else 0
            if recipe['avg_rating'] is not None:
                recipe['avg_rating'] = float(recipe['avg_rating'])
            
        return jsonify(recipes), 200

    except Exception as e:
        print(f"레시피 로드 중 서버 오류 발생: {e}")
        return jsonify({"message": "레시피 목록을 불러오는 데 실패했습니다. 서버 로그를 확인하세요."}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()

@bp.route('/api/reviews', methods=['POST'])
def submit_review():
    """클라이언트로부터 받은 리뷰 데이터를 DB에 저장합니다. (user_id 사용)"""
    data = request.get_json()
    
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return jsonify({"message": "인증 토큰이 누락되었습니다."}), 401

    token = auth_header.split(" ")[1]
    
    try:
        current_user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"message": "인증 토큰이 유효하지 않거나 만료되었습니다."}), 401
    
    recipe_id = data.get('recipe_id')
    rating = data.get('rating')
    comment = data.get('comment')
    
    if not all([recipe_id, rating, comment]):
        return jsonify({"message": "필수 데이터 (레시피 ID, 평점, 댓글)가 누락되었습니다."}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        insert_query = """
        INSERT INTO recipe_reviews (recipe_id, user_id, rating, comment)
        VALUES (%s, %s, %s, %s)
        """
        cursor.execute(insert_query, (recipe_id, current_user_id, rating, comment))
        
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({"message": "리뷰가 성공적으로 등록되었습니다."}), 201

    except Exception as e:
        return jsonify({"message": "리뷰 등록 중 서버 오류가 발생했습니다. DB 로그를 확인하세요."}), 500


@bp.route('/api/recipes/<int:recipe_id>/reviews', methods=['GET'])
def get_recipe_reviews(recipe_id):
    """특정 레시피의 모든 리뷰 목록을 가져와 반환합니다. (user_id로 조회)"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = f"""
        SELECT 
            r.review_id, 
            r.user_id, 
            u.username AS user_username, 
            r.rating, 
            r.comment, 
            r.created_at
        FROM recipe_reviews r
        JOIN {Config.USER_TABLE} u ON r.user_id = u.id
        WHERE r.recipe_id = %s
        ORDER BY r.created_at DESC
        """
        cursor.execute(query, (recipe_id,))
        reviews = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return jsonify(reviews), 200

    except Exception as e:
        print(f"리뷰 로드 중 서버 오류 발생 (Recipe ID: {recipe_id}): {e}")
        return jsonify({"message": "리뷰 목록을 불러오는 데 실패했습니다."}), 500

@bp.route(f'/api/favorites/<int:recipe_id>', methods=['POST'])
def add_favorite(recipe_id):
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"message": "인증 토큰이 필요합니다."}), 401
        
    try:
        user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"message": "인증 토큰이 유효하지 않거나 만료되었습니다."}), 401

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"message": f"데이터베이스 연결 오류: {conn}"}), 500
        
    cursor = conn.cursor()

    try:
        query = f"INSERT INTO {Config.FAVORITES_TABLE} (user_id, recipe_id) VALUES (%s, %s)"
        cursor.execute(query, (user_id, recipe_id))
        conn.commit()
        
        return jsonify({"message": "즐겨찾기에 추가되었습니다."}), 201
        
    except Exception as e:
        conn.rollback()
        # 중복 등은 처리 생략 가능 또는 세분화 가능
        print(f"즐겨찾기 추가 오류: {e}")
        return jsonify({"message": "즐겨찾기 추가에 실패했습니다."}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

@bp.route(f'/api/favorites/<int:recipe_id>', methods=['DELETE'])
def remove_favorite(recipe_id):
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"message": "인증 토큰이 필요합니다."}), 401

    try:
        user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"message": "인증 토큰이 유효하지 않거나 만료되었습니다."}), 401

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"message": f"데이터베이스 연결 오류: {conn}"}), 500
        
    cursor = conn.cursor()

    try:
        query = f"DELETE FROM {Config.FAVORITES_TABLE} WHERE user_id = %s AND recipe_id = %s"
        deleted_count = cursor.execute(query, (user_id, recipe_id))
        conn.commit()
        
        return jsonify({"message": "즐겨찾기가 해제되었습니다."}), 200
        
    except Exception as e:
        conn.rollback()
        print(f"즐겨찾기 삭제 서버 오류: {e}")
        return jsonify({"message": "서버 오류가 발생했습니다."}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

@bp.route('/api/trending_recipes', methods=['GET'])
def get_trending_recipes():
    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"message": f"데이터베이스 연결 오류: {conn}"}), 500
        
    cursor = conn.cursor(dictionary=True)
    
    one_week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')

    try:
        trending_query = f"""
            SELECT 
                t1.recipe_id, 
                COUNT(t1.recipe_id) AS favorite_count
            FROM {Config.FAVORITES_TABLE} t1
            JOIN {Config.RECIPE_TABLE} r ON t1.recipe_id = r.id
            WHERE t1.added_at >= %s AND r.recipe_image_url IS NOT NULL AND r.recipe_image_url != '' AND r.recipe_image_url NOT LIKE '%%icon_vod.png%%'
            GROUP BY t1.recipe_id
            ORDER BY favorite_count DESC, t1.recipe_id ASC
            LIMIT 4;
        """
        cursor.execute(trending_query, (one_week_ago,))
        trending_data = cursor.fetchall()

        trending_recipes = []
        if trending_data:
            recipe_ids = [item['recipe_id'] for item in trending_data]
            
            recipe_detail_query = f"""
                SELECT
                    r.id, 
                    r.recipe_title, 
                    r.recipe_image_url,
                    r.recipe_url AS link,
                    COALESCE(CAST(AVG(rev.rating) AS DECIMAL(10, 2)), 0.0) AS avg_rating, 
                    COUNT(rev.rating) AS review_count
                FROM {Config.RECIPE_TABLE} r
                LEFT JOIN {Config.REVIEW_TABLE} rev ON r.id = rev.recipe_id
                WHERE r.id IN ({', '.join(['%s'] * len(recipe_ids))})
                GROUP BY r.id, r.recipe_title, r.recipe_image_url
            """
            cursor.execute(recipe_detail_query, recipe_ids)
            detail_data = cursor.fetchall()

            detail_map = {}
            for item in detail_data:
                raw_rating = item.get('avg_rating') 
                item['avg_rating'] = float(raw_rating) if raw_rating is not None else 0.0
                detail_map[item['id']] = item

            for item in trending_data:
                recipe_id = item['recipe_id']
                if recipe_id in detail_map:
                    recipe_info = detail_map[recipe_id]
                    trending_recipes.append({
                        'id': recipe_info['id'],
                        'title': recipe_info['recipe_title'],
                        'img_path': recipe_info['recipe_image_url'],
                        'link': recipe_info['link'],
                        'avg_rating': recipe_info['avg_rating'],
                        'favorite_count': item['favorite_count']
                    })
        return jsonify(trending_recipes), 200

    except Exception as err:
        print(f"MySQL Error: {err}")
        return jsonify({"message": "데이터베이스 조회 중 오류가 발생했습니다."}), 500
    finally:
        cursor.close()
        conn.close()

@bp.route('/api/mypage/favorites', methods=['GET'])
def get_user_favorites():
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"message": "인증 토큰이 필요합니다."}), 401
        
    try:
        user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"message": "유효하지 않은 인증 토큰입니다."}), 401

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"message": f"데이터베이스 연결 오류: {conn}"}), 500
        
    cursor = conn.cursor(dictionary=True)

    try:
        query = f"""
            SELECT 
                r.id, 
                r.recipe_title AS title, 
                r.recipe_image_url AS image, 
                r.recipe_url AS link,
                COALESCE(CAST(AVG(rev.rating) AS DECIMAL(10, 2)), 0.0) AS avg_rating
            FROM {Config.FAVORITES_TABLE} uf
            JOIN {Config.RECIPE_TABLE} r ON uf.recipe_id = r.id
            LEFT JOIN {Config.REVIEW_TABLE} rev ON r.id = rev.recipe_id
            WHERE uf.user_id = %s
            GROUP BY r.id, r.recipe_title, r.recipe_image_url, r.recipe_url
            ORDER BY uf.added_at DESC;
        """
        cursor.execute(query, (user_id,))
        favorite_recipes = cursor.fetchall()

        for recipe in favorite_recipes:
            raw_rating = recipe.get('avg_rating')
            recipe['avg_rating'] = float(raw_rating) if raw_rating is not None else 0.0
        
        return jsonify({"favorites": favorite_recipes}), 200
        
    except Exception as e:
        print(f"즐겨찾기 목록 조회 서버 오류: {e}")
        return jsonify({"message": "즐겨찾기 목록 조회 중 서버 오류가 발생했습니다."}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()

@bp.route('/api/mypage/data', methods=['GET'])
def get_mypage_data():
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"message": "인증 토큰이 필요합니다."}), 401
        
    try:
        user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"message": "유효하지 않은 인증 토큰입니다."}), 401

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"message": f"데이터베이스 연결 오류: {conn}"}), 500
        
    cursor = conn.cursor(dictionary=True)

    try:
        user_query = f"SELECT username, full_name FROM {Config.USER_TABLE} WHERE id = %s"
        cursor.execute(user_query, (user_id,))
        user_info = cursor.fetchone()
        
        if not user_info:
            return jsonify({"message": "사용자 정보를 찾을 수 없습니다."}), 404

        review_count_query = f"SELECT COUNT(*) AS review_count FROM {Config.REVIEW_TABLE} WHERE user_id = %s"
        cursor.execute(review_count_query, (user_id,))
        review_count = cursor.fetchone()['review_count']
        
        favorites_count_query = f"SELECT COUNT(*) AS favorites_count FROM {Config.FAVORITES_TABLE} WHERE user_id = %s"
        cursor.execute(favorites_count_query, (user_id,))
        favorites_count = cursor.fetchone()['favorites_count']
        
        return jsonify({
            "username": user_info['username'],
            "full_name": user_info['full_name'],
            "review_count": review_count,
            "favorites_count": favorites_count
        }), 200
        
    except Exception as e:
        print(f"마이페이지 데이터 조회 서버 오류: {e}")
        return jsonify({"message": "마이페이지 데이터 조회 중 서버 오류가 발생했습니다."}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        conn.close()


@bp.route('/api/ai/analyze', methods=['POST'])
def analyze_ai_input():
    """
    Multimodal Analysis Endpoint.
    Accepts: 'image' (file) OR 'text' (json field).
    Flow: Input -> Gemini (Extraction) -> PLU Matcher (Grounding) -> Candidates
    """
    # 1. Auth Check
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"message": "인증 토큰이 필요합니다."}), 401
    try:
        get_user_id_from_token(token)
    except Exception:
        return jsonify({"message": "유효하지 않은 인증 토큰입니다."}), 401

    # 2. Extract Logic (Image vs Text)
    # If image file present -> Vision analysis
    # If text present -> Gemini Text Parsing
    
    ai_client = GeminiClient()
    extracted_items = []
    
    try:
        if 'image' in request.files:
            file = request.files['image']
            
            # [DEBUG] Check file size to confirm upload
            file.stream.seek(0)
            blob = file.read()
            print(f"[DEBUG] Uploaded File: {file.filename}, Size: {len(blob)} bytes, Type: {file.mimetype}")
            if len(blob) == 0:
                 print("[DEBUG] CRITICAL: File is empty!")
            file.stream.seek(0) # Reset pointer
            
            # Check analysis type sent by frontend
            analysis_type = request.form.get('type', 'fridge')
            
            if analysis_type == 'receipt':
                extracted_items = ai_client.analyze_receipt_image(file) # Pass FileStorage directly
            else:
                extracted_items = ai_client.analyze_image(file) # Pass FileStorage directly
            
        elif request.json and 'text' in request.json:
            text_input = request.json['text']
            # Basic validation/cleaning could happen here
            extracted_items = ai_client.parse_receipt_text(text_input) 
            
        else:
            return jsonify({"error": "이미지 파일 또는 텍스트 입력이 필요합니다."}), 400
            
    except Exception as e:
        error_msg = str(e)
        status_code = 500
        
        # Handle Rate Limits / Resource Exhausted
        if "429" in error_msg or "Resource exhausted" in error_msg:
            print(f"[AI_API] Gemini Rate Limit: {error_msg}")
            status_code = 503 # Service Unavailable
            error_msg = "AI 분석 요청이 너무 많습니다. 30초 후 다시 시도해주세요. (Google Gemini 할당량 초과)"
        else:
            print(f"AI Analysis Error: {e}")
            error_msg = f"AI 분석 중 오류 발생: {error_msg}"
            
        return jsonify({"error": error_msg}), status_code

    # DEBUG: Log to file because terminal is buffering
    with open("debug_gemini.log", "a", encoding="utf-8") as f:
        f.write(f"\n\n[REQ {datetime.now()}] Type: {request.form.get('type')}\n")

    if not extracted_items:
        with open("debug_gemini.log", "a", encoding="utf-8") as f:
            f.write("[DEBUG] No items extracted from Gemini (Empty Response)\n")
            
        print("[DEBUG] No items extracted from Gemini (Empty Response)")
        return jsonify({
            "candidates": [], 
            "error": "AI가 식재료를 식별하지 못했습니다. 사진을 더 밝은 곳에서 찍거나, 가까이서 다시 촬영해 주세요.",
            "raw_debug": "See debug_gemini.log" 
        }), 422 

    with open("debug_gemini.log", "a", encoding="utf-8") as f:
        f.write(f"[DEBUG] Gemini Extracted: {json.dumps(extracted_items, ensure_ascii=False)}\n")

    # 3. Grounding Logic (PLU matching)
    matcher = PLUMatchingEngine()
    final_results = []
    
    extracted_items = extracted_items if isinstance(extracted_items, list) else [extracted_items]
    
    for item in extracted_items:
        # Match each item against DB
        print(f"[DEBUG] Processing Item: {item}")
        match_result = matcher.find_best_match(item)
        print(f"[DEBUG] Match Result: {match_result}")
        final_results.append(match_result)
        
        # Log UNCLASSIFIED items to DB if needed (Optional: Logic to save to unclassified_inventory immediately or wait for user feedback)
        # For now, we return to UI. UI can assume 'PENDING' status items need review.

    return jsonify({"candidates": final_results}), 200


@bp.route('/api/ai/confirm', methods=['POST'])
def confirm_ai_items():
    """
    [AI 분석 결과 저장 API]
    요청 받은 상품 정보를 기반으로:
    1. 기준 정보(plu_products)를 갱신(UPSERT)하고,
    2. 사용자 냉장고(plu_expiry_info)에 재고를 등록합니다.
    """
    auth_header = request.headers.get('Authorization')
    token = auth_header.split(' ')[1] if auth_header and ' ' in auth_header else None
    
    if not token:
        return jsonify({"message": "인증 토큰이 필요합니다."}), 401
    try:
        user_id = get_user_id_from_token(token)
    except Exception:
        return jsonify({"message": "유효하지 않은 인증 토큰입니다."}), 401
        
    data = request.json
    items = data.get('items', [])
    
    if not items:
        return jsonify({"error": "저장할 항목이 없습니다."}), 400

    conn = get_db_connection()
    if isinstance(conn, str):
        return jsonify({"error": f"DB 연결 오류: {conn}"}), 500
        
    cursor = conn.cursor()
    success_count = 0
    
    try:
        for item in items:
            # 1. 데이터 추출
            plu = item.get('plu_code')
            prod_name = item.get('product_name')
            major_cat = item.get('major_category') # 대분류 (예: 과자류)
            middle_cat = item.get('minor_category') # 중분류 (예: 초콜릿류) - Frontend key is minor_category
            
            qty = item.get('quantity', 1)
            expiry = item.get('expiry_date')
            
            if not plu or not expiry:
                continue

            try:
                qty_int = int(qty)
            except:
                qty_int = 1

            # [1단계: 상품 정보 저장 (plu_products)]
            # 비록 PLU가 존재하더라도, AI가 분석한 최신 정보(상품명, 대분류, 중분류)로 덮어씌운다.
            upsert_query = f"""
                INSERT INTO {Config.PRODUCT_MASTER_TABLE} 
                (`PLU코드`, `상품명`, `대분류`, `중분류`)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                `상품명` = VALUES(`상품명`),
                `대분류` = VALUES(`대분류`),
                `중분류` = VALUES(`중분류`)
            """
            cursor.execute(upsert_query, (plu, prod_name, major_cat, middle_cat))

            # [2단계: 내 냉장고 재고 등록 (plu_expiry_info)]
            # 목적: 위 상품을 사용자의 냉장고 목록에 추가
            insert_inventory_query = f"""
                INSERT INTO {Config.EXPIRY_INFO_TABLE} 
                (`PLU코드`, `유통기한`, `등록일`, `user_id`)
                VALUES (%s, %s, NOW(), %s)
            """
            
            # 수량만큼 반복 등록
            for _ in range(qty_int):
                cursor.execute(insert_inventory_query, (plu, expiry, user_id))
                success_count += 1
                
        conn.commit()
        return jsonify({"message": f"{success_count}개 항목이 저장되었습니다.", "saved_count": success_count}), 201
        
    except Exception as e:
        conn.rollback()
        print(f"Batch Save Error: {e}")
        return jsonify({"error": "저장 중 오류가 발생했습니다."}), 500
    finally:
        cursor.close()
        conn.close()
