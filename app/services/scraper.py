import requests
from bs4 import BeautifulSoup
import re
from lxml import html

class KoreanNetScraper:
    base_url = "https://www.koreannet.or.kr/front/allproduct/prodSrchList.do"

    def search_product(self, product_name):
        """
        Search for a product on KoreanNet and return details of the best match.
        """
        try:
            # 1. Search Request
            params = {
                'query': product_name,
                'searchQuery': product_name,
                'pageIndex': 1,
                'pageSize': 10
            }
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Referer': 'https://www.koreannet.or.kr/',
                'Accept-Language': 'ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7'
            }

            response = requests.get(self.base_url, params=params, headers=headers, timeout=5)
            
            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                f.write(f"[SCRAPER_STATUS] Search: '{product_name}', Status: {response.status_code}\n")
            
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'lxml')

            result = self._parse_first_result(soup, product_name)
            
            # 2. Retry Logic: If no result, try shorter query
            if not result:
                parts = product_name.split()
                if len(parts) > 1:
                    retry_name = " ".join(parts[:-1]) # Drop last word (e.g. '초콜릿' or '113g')
                    with open("debug_gemini.log", "a", encoding="utf-8") as f:
                        f.write(f"[SCRAPER_RETRY] No result for '{product_name}'. Trying '{retry_name}'...\n")
                    return self.search_product(retry_name)
            
            return result

        except Exception as e:
            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                f.write(f"[SCRAPER_ERROR] {product_name}: {str(e)}\n")
            return None

    def _parse_first_result(self, soup, search_query):
        try:
            # 1. Find the first product entry
            # Usually inside div.prod_list_box or a table row
            container = soup.select_one('.prod_list_box') or soup.select_one('.list_txt') or soup.select_one('li.item')
            
            if not container:
                # Fallback: search loosely for GTIN in any part of the page
                gtin_element = soup.find(string=re.compile(r'\b\d{8,14}\b'))
                if not gtin_element:
                    # Log snippet of text for debugging why search failed
                    snippet = soup.get_text()[:500].replace('\n', ' ')
                    with open("debug_gemini.log", "a", encoding="utf-8") as f:
                        f.write(f"[SCRAPER_DEBUG] No GTIN found. Page Snippet: {snippet}\n")
                    return None
                container = gtin_element.find_parent('div') or gtin_element.find_parent('li')

            # Extract Barcode (PLU)
            gtin_text = container.get_text()
            match = re.search(r'\b\d{8,14}\b', gtin_text)
            plu_code = match.group(0) if match else "00000000"

            # Extract Name
            name_elem = container.find('a') or container.find('strong')
            korean_name = name_elem.get_text(strip=True) if name_elem else "알 수 없는 상품"

            # 2. Get Detail Page Link
            # KoreanNet uses onclick="moveView('880...')" or similar
            detail_params = {}
            links = container.find_all('a')
            for link in links:
                onclick = link.get('onclick', '')
                # Pattern: moveView('880123456789')
                move_match = re.search(r"moveView\(['\"](\d+)['\"]\)", onclick)
                if move_match:
                    detail_params['gtin'] = move_match.group(1)
                    break

            # 3. Request Detail Page for Precise Category
            major, minor = "기타", "기타"
            if detail_params:
                view_url = "https://www.koreannet.or.kr/front/allproduct/prodSrchView.do"
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    'Referer': self.base_url
                }
                try:
                    view_res = requests.get(view_url, params=detail_params, headers=headers, timeout=5)
                    if view_res.ok:
                        # Use lxml for XPath support
                        from lxml import html
                        view_tree = html.fromstring(view_res.text)
                        
                        # XPath Constants
                        XPATH_BARCODE = '/html/body/div[2]/form/div/div/div[3]/div[2]/div[2]/div[1]/div[2]'
                        XPATH_CATEGORY = '/html/body/div[2]/form/div/div/div[3]/div[2]/div[2]/div[2]/div[2]'
                        XPATH_NAME = '/html/body/div[2]/form/div/div/div[3]/div[2]/div[2]/div[3]/div[2]'
                        
                        # Extract Category
                        category_elements = view_tree.xpath(XPATH_CATEGORY)
                        if category_elements:
                            full_category_text = category_elements[0].text_content().strip()
                            # Expected format: 가공식품 > 과자류 > 사탕류 > 초콜릿류
                            
                            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                                f.write(f"[SCRAPER_DETAIL] XPath Category: '{full_category_text}'\n")

                            if full_category_text:
                                cats = [c.strip() for c in full_category_text.split('>')]
                                
                                # Logic: Major=2nd (index 1), Minor=Last (index -1)
                                if len(cats) >= 2:
                                    major = cats[1] # 2nd item
                                    minor = cats[-1] # Last item
                                elif len(cats) == 1:
                                    major = cats[0]
                                    minor = cats[0]
                        else:
                             with open("debug_gemini.log", "a", encoding="utf-8") as f:
                                f.write(f"[SCRAPER_DETAIL] XPath Category Not Found\n")

                except Exception as ve:
                    print(f"[Scraper] View Detail Error: {ve}")
                except Exception as ve:
                    print(f"[Scraper] View Detail Error: {ve}")

            with open("debug_gemini.log", "a", encoding="utf-8") as f:
                f.write(f"[SCRAPER_RESULT] Name: {korean_name} -> Major: {major}, Minor: {minor}\n")

            return {
                "plu_code": plu_code,
                "korean_name": korean_name,
                "major_category": major,
                "minor_category": minor
            }

        except Exception as e:
            print(f"[Scraper] Parse Error: {e}")
            return None
