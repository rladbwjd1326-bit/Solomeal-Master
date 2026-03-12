import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

from app.services.plu_matcher import PLUMatchingEngine

def test_fallback():
    matcher = PLUMatchingEngine()
    
    # Test item with category
    item_data = {
        "name": "Test Product",
        "category": "Processed Food",
        "quantity": 1
    }
    
    result = matcher._create_unclassified_response(item_data)
    
    print("Result:", result)
    
    if result['major_category'] == "Processed Food" and result['minor_category'] == "Processed Food":
        print("SUCCESS: Fallback logic works!")
    else:
        print("FAILURE: Fallback logic failed.")

if __name__ == "__main__":
    test_fallback()
