from difflib import SequenceMatcher
from ..database import get_db_connection
from ..config import Config
import json
from datetime import datetime

# from ..services.scraper import KoreanNetScraper # Scraper Deprecated

class PLUMatchingEngine:
    AUTO_ACCEPT_THRESHOLD = 0.85 
    
    def __init__(self):
        # self.scraper = KoreanNetScraper() # Scraper Removed
        pass

    def find_best_match(self, item_data):
        """
        Find best PLU match for a given AI-parsed item.
        [UPDATED] Strictly prioritize AI Results. Disable Fuzzy DB Search.
        """
        ai_name = item_data.get('product_name', '').strip()
        major_cat = item_data.get('major_category', '').strip()
        middle_cat = item_data.get('middle_category', '').strip()
        ai_plu = item_data.get('plu_code', '').strip()
        
        # [User Request] 1. Disable DB Similarity Search
        # We do NOT fetch from DB based on name similarity anymore.
        # candidates = self._fetch_candidates_from_db(major_cat, ai_name) 
        
        # [User Request] 2. Create AI Candidate as Priority #0
        ai_candidate = {
            "plu_idx": None, # New item
            "plu_code": ai_plu, 
            "korean_name": ai_name,
            "major_category": major_cat,
            "minor_category": middle_cat,
            "score": 1.0 # Force 100% confidence for AI result
        }

        # We can optionally look up EXACT PLU match just to fill plu_idx if valuable, 
        # but User said "AI data... 0th priority". 
        # So we just use AI data.
        
        scored_candidates = [ai_candidate]
        
        # Return formatted response
        return {
            "plu_idx": None,
            "plu_code": ai_plu,
            "korean_name": ai_name,
            "major_category": major_cat, 
            "minor_category": middle_cat,
            "match_score": 1.0, # 100%
            "status": "CONFIRMED", # AI is trusted
            "detected_qty": item_data.get('quantity', 1),
            "candidates": scored_candidates # AI is the only candidate
        }

    def _fetch_candidates_from_db(self, category, name):
        """
        Fetch potential PLU items from DB.
        """
        try:
            conn = get_db_connection()
            if isinstance(conn, str): 
                print(f"DB Error: {conn}")
                return []
                
            cursor = conn.cursor(dictionary=True)
            
            tokens = name.split()
            search_term = f"%{tokens[0]}%" if tokens else "%"
            
            query = f"""
                SELECT * FROM {Config.PRODUCT_MASTER_TABLE} 
                WHERE 상품명 LIKE %s 
                LIMIT 20
            """
            
            cursor.execute(query, (search_term,))
            results = cursor.fetchall()
            print(f"[DEBUG] DB Search Term: {search_term}, Results Count: {len(results)}")
            
            candidate_list = []
            for row in results:
                candidate_list.append({
                    "plu_idx": row.get('id'), 
                    "plu_code": row.get('plu_code') or row.get('PLU코드'), 
                    "korean_name": row.get('korean_name') or row.get('상품명'),
                })
                
            cursor.close()
            conn.close()
            return candidate_list
        except Exception as e:
            print(f"PLU Matcher DB Error: {e}")
            return []

    def _calculate_score(self, item_data, candidate):
        ai_name = item_data.get('product_name', '')
        cand_name = candidate.get('korean_name', '')
        
        name_sim = SequenceMatcher(None, ai_name, cand_name).ratio()
        final_score = name_sim 
        
        if ai_name == cand_name:
            final_score += 0.1 
            
        return min(final_score, 1.0)

    def _create_unclassified_response(self, item_data):
        # Directly use AI-provided categories
        return {
            "plu_idx": None,
            "plu_code": item_data.get('plu_code'), # Use AI predicted code
            "korean_name": item_data.get('product_name'),
            "category": item_data.get('major_category'), # For potential legacy usage
            "major_category": item_data.get('major_category', '기타'), 
            "minor_category": item_data.get('middle_category', '기타'), 
            "match_score": 0.0,
            "status": "UNCLASSIFIED",
            "detected_qty": item_data.get('quantity', 1),
            "candidates": []
        }
