import jwt
from .config import Config

ALGORITHM = "HS256"

def get_user_id_from_token(token):
    """JWT 토큰을 디코딩하여 user_id를 추출합니다."""
    try:
        # 토큰 디코딩
        payload = jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=[ALGORITHM])
        # 토큰 페이로드에 'user_id'가 포함되어 있다고 가정 (이전 토큰 분석 결과: {'user_id': 1, ...})
        user_id = payload.get('user_id') 
        if user_id is None:
             raise ValueError("토큰에 'user_id' 클레임이 없습니다.")
        return int(user_id) # DB의 user_id는 INT이므로 숫자로 반환

    except jwt.ExpiredSignatureError:
        print("토큰 만료 오류")
        raise
    except jwt.InvalidTokenError:
        print("유효하지 않은 토큰 오류")
        raise
    except Exception as e:
        print(f"토큰 처리 중 알 수 없는 오류 발생: {e}")
        raise
