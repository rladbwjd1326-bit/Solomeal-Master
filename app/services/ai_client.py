import google.generativeai as genai
from flask import current_app
import json
import re

class GeminiClient:
    def __init__(self):
        genai.configure(api_key=current_app.config['GEMINI_API_KEY'])
        # [수정] 모델 목록 중 가장 성능이 좋은 2.0 Flash 모델 사용
        self.model = genai.GenerativeModel('gemini-2.0-flash')

    def analyze_image(self, file_storage):
        """
        Analyze fridge image to identify ingredients using Gemini 2.0 Flash.
        Returns a list of dictionaries with product_name, quantity, major_category, middle_category, attributes.
        """
        # Read file bytes securely
        file_storage.stream.seek(0)
        image_bytes = file_storage.read()
        mime_type = file_storage.mimetype or 'image/jpeg'
        
        image_part = {'mime_type': mime_type, 'data': image_bytes}
        
        prompt = """
        너는 대한민국 유통표준코드(KoreanNet) 및 전 세계 유통 상품 데이터베이스 전문가야. 
        이미지 속 상품을 분석하여 아래의 [분류 규칙]을 엄격히 준수하여 JSON 형식으로만 응답해.

        [분류 규칙]
        1. 코드 식별: 제품의 외형, 로고, 디자인을 분석하여 해당 상품의 '표준 바코드(8자리 또는 13자리)' 혹은 '대표 PLU 코드'를 너의 지식을 바탕으로 찾아내 'plu_code' 필드에 입력해. (사진에 바코드가 없더라도, 해당 상품("밀카 오레오" 등)의 통용되는 바코드 번호를 추정해서라도 반드시 채워넣도록 노력해. 빈 문자열은 최후의 수단으로만 사용.)
        2. 계층 필터링: 1단계(가공식품 등)와 3단계(사탕류 등)는 무시한다.
        3. 대분류(major_category) 설정: 코리안넷 2단계를 적용한다. (예: 과자류, 음료, 유제품, 채소류, 과일류, 축산물, 수산물)
        4. 중분류(middle_category) 설정: 코리안넷 4단계(구체적 종류)를 적용한다. (예: 초콜릿류, 탄산음료, 우유, 잎채소, 사과, 돼지고기, 생선류)
        5. 매핑 예시: 밀카 오레오는 [가공식품 > 과자류 > 사탕류 > 초콜릿류] 체계이므로 {"major_category": "과자류", "middle_category": "초콜릿류"}로 출력한다.

        [응답 JSON 양식]
        Output ONLY a valid JSON array of objects. Example:
        [
            {
              "plu_code": "8801234567890",
              "major_category": "과자류",
              "middle_category": "초콜릿류",
              "product_name": "밀카 오레오 초콜릿",
              "quantity": 1,
              "features": "보라색 포장, 오레오 쿠키 함유",
              "freshness": "GOOD"
            }
        ]
        """
        
        try:
            response = self.model.generate_content([prompt, image_part])
            print(f"[DEBUG] Gemini Raw Response (Image): {response.text}")
            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                f.write(f"[RAW GEMINI IMAGE V2.0]: {response.text}\n")
            return self._clean_and_parse_json(response.text)
        except Exception as e:
            print(f"Gemini Image Analysis Error: {e}")
            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                f.write(f"[ERROR GEMINI IMAGE]: {str(e)}\n")
            raise e # Raise to let API handle status codes

    def analyze_receipt_image(self, file_storage):
        """
        Analyze receipt image (Multimodal) to identify purchase items.
        """
        # Read file bytes securely
        file_storage.stream.seek(0)
        image_bytes = file_storage.read()
        mime_type = file_storage.mimetype or 'image/jpeg'

        image_part = {'mime_type': mime_type, 'data': image_bytes}

        prompt = """
        너는 대한민국 유통표준코드(KoreanNet) 및 영수증 분석 전문가야.
        영수증 이미지를 정밀 분석하여 식품 항목만 추출하고, 아래 [분류 규칙]을 엄격히 준수하여 JSON 형식으로만 응답해.

        [분류 규칙]
        1. 식품 추출: 비식품, 합계, 세금, 매장 정보는 제외하고 오직 '식품' 관련 품목만 식별한다.
        2. 코드 추정: 영수증에 바코드 번호가 있다면 'plu_code'에 입력한다. 만약 없다면, 상품명("오레오" 등)을 기반으로 통용되는 표준 바코드를 추정하여 입력해라. (빈 문자열 지양)
        3. 계층 필터링: '가공식품', '신선식품' 등 1단계와 '사탕류' 등 3단계는 건너뛴다.
        4. 대분류(major_category) 설정: 코리안넷 2단계를 적용한다. (예: 과자류, 음료, 유제품, 채소류, 과일류, 축산물, 수산물, 조미료)
        5. 중분류(middle_category) 설정: 코리안넷 4단계(구체적 종류)를 적용한다. (예: 초콜릿류, 탄산음료, 우유, 잎채소, 사과, 돼지고기, 생선류)
        6. 예시: '오레오' -> {"major_category": "과자류", "middle_category": "초콜릿류"}, '삼다수' -> {"major_category": "음료", "middle_category": "생수"}

        [응답 JSON 양식]
        Output ONLY a valid JSON array of objects:
        [
            {
              "product_name": "영수증에 표기된 상품명 (한국어)",
              "quantity": 1,
              "major_category": "과자류",
              "middle_category": "초콜릿류",
              "plu_code": "880..."
            }
        ]
        """
        
        try:
            response = self.model.generate_content([prompt, image_part])
            print(f"[DEBUG] Gemini Raw Response (Receipt): {response.text}")
            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                f.write(f"[RAW GEMINI RECEIPT V2.0]: {response.text}\n")
            return self._clean_and_parse_json(response.text)
        except Exception as e:
            print(f"Gemini Receipt Image Analysis Error: {e}")
            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                f.write(f"[ERROR GEMINI RECEIPT]: {str(e)}\n")
            raise e

    def parse_receipt_text(self, ocr_text):
        """
        Parse raw OCR text from receipt into structured item list.
        """
        # Privacy Masking (Simple Regex for Credit Card / Phone)
        masked_text = re.sub(r'\d{4}-\d{4}-\d{4}-\d{4}', '****-****-****-****', ocr_text)
        masked_text = re.sub(r'01[016789]-\d{3,4}-\d{4}', '010-****-****', masked_text)

        prompt = f"""
        너는 대한민국 유통표준코드(KoreanNet) 및 영수증 분석 전문가야.
        아래 영수증 텍스트(OCR 결과)에서 식품 항목만 추출하고, [분류 규칙]을 엄격히 준수하여 JSON 형식으로만 응답해.

        [분류 규칙]
        1. 식품 추출: 비식품, 합계, 세금, 매장 정보는 제외하고 오직 '식품' 품목만 식별한다.
        2. 코드 추정: 상품명을 기반으로 통용되는 표준 바코드(GTIN)를 추정하여 'plu_code'에 채워 넣어라. (빈 문자열 지양)
        3. 계층 필터링: '가공식품' 등 1단계와 '사탕류' 등 3단계는 건너뛴다.
        4. 대분류(major_category) 설정: 코리안넷 2단을 적용한다. (예: 과자류, 음료, 유제품, 채소류, 과일류)
        5. 중분류(middle_category) 설정: 코리안넷 4단을 적용한다. (예: 초콜릿류, 탄산음료, 우유, 잎채소, 사과)

        Receipt Text:
        {masked_text}

        [응답 JSON 양식]
        Output ONLY a valid JSON array of objects:
        [
            {
              "product_name": "상품명",
              "quantity": 1,
              "major_category": "과자류",
              "middle_category": "초콜릿류",
              "plu_code": "880..." 
            }
        ]
        """

        try:
            response = self.model.generate_content(prompt)
            print(f"[DEBUG] Gemini Raw Response (Text): {response.text}")
            return self._clean_and_parse_json(response.text)
        except Exception as e:
            print(f"Gemini Receipt Parsing Error: {e}")
            return []

    def _clean_and_parse_json(self, text):
        """
        Helper to extract JSON list from markdown code blocks or raw text.
        """
        try:
            # 1. Remove Markdown Code Blocks matches (```json ... ``` or ``` ... ```)
            text = re.sub(r'```(?:json)?', '', text)
            text = text.replace('```', '')
            
            # 2. Find the first '[' and last ']' to isolate the array
            start = text.find('[')
            end = text.rfind(']')
            
            if start != -1 and end != -1:
                json_str = text[start:end+1]
                return json.loads(json_str)
            
            print(f"[DEBUG] JSON Parse Failed: No list found in '{text}'")
            return []
        except json.JSONDecodeError as e:
            print(f"[DEBUG] JSON Decode Error: {e} | Text: {text}")
            return []
