import json
import requests
from typing import Dict, Any, List, Optional

class GoogleCustomSearchClient:
    def __init__(self, api_key: str, search_engine_id: str):
        self.api_key = api_key
        self.search_engine_id = search_engine_id
        self.base_url = "https://www.googleapis.com/customsearch/v1"
    
    def search(self, query: str, num_results: int = 5) -> List[Dict[str, str]]:

        print(f"🔍 Starting Google Custom Search API call")
        print(f"   - Query: '{query}'")
        print(f"   - Results requested: {num_results}")
        
        params = {
            'key': self.api_key,
            'cx': self.search_engine_id,
            'q': query,
            'num': min(num_results, 10)  # API limit: max 10
        }
        
        try:
            response = requests.get(self.base_url, params=params)
            
            if response.status_code != 200:
                print(f"❌ API request failed: {response.status_code}")
                response.raise_for_status()
            
            data = response.json()
            print(f"✅ Received JSON response")
            
            results = []
            if 'items' in data:
                print(f"✅ Found {len(data['items'])} search results")
                for item in data['items']:
                    results.append({
                        'title': item.get('title', ''),
                        'link': item.get('link', ''),
                        'snippet': item.get('snippet', ''),
                        'displayLink': item.get('displayLink', '')
                    })
            else:
                print("⚠️ No search results ('items' key missing)")
                if 'error' in data:
                    print(f"❌ API error: {data['error']}")
            
            print(f"🎯 Total results to return: {len(results)}")
            return results
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Network request error: {e}")
            return []
        except ValueError as e:
            print(f"❌ JSON parsing error: {e}")
            return []
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return []

class SearchTool:
    def __init__(self, search_client: GoogleCustomSearchClient):
        self.search_client = search_client
    
    def get_function_schema(self) -> dict:

        return {
            "type": "function",
            "function": {
                "name": "search",
                "description": "Search for latest information. Use when you need stock prices, performance data, news, etc.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                "description": "Keyword or question to search for"
                        },
                        "num_results": {
                            "type": "integer",
                            "description": "Number of results (default: 5)",
                            "default": 5
                        }
                    },
                    "required": ["query"]
                }
            }
        }
    
    def execute_search(self, arguments: dict) -> str:

        query = arguments.get("query", "")
        num_results = arguments.get("num_results", 5)
        
        print(f"🔍 Executing search: '{query}'")
        
        results = self.search_client.search(query, num_results)
        
        if not results:
            return f"No search results found for '{query}'."
        
        # Return search results as JSON
        formatted_results = {
            "query": query,
            "results": []
        }
        
        for result in results:
            formatted_results["results"].append({
                "title": result.get('title', ''),
                "link": result.get('link', ''),
                "snippet": result.get('snippet', ''),
                "source": result.get('displayLink', '')
            })
        
        return json.dumps(formatted_results, ensure_ascii=False, indent=2) 