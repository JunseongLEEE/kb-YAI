

import json
import requests
import openai
from typing import List, Dict, Any, Optional
from search_tool import GoogleCustomSearchClient
import time

class BaseLLMClient:

    
    def __init__(self, api_key: str, search_client: GoogleCustomSearchClient = None):
        self.api_key = api_key
        self.search_client = search_client
    
    def chat(self, messages: List[Dict], tools=None, tool_choice=None):

        raise NotImplementedError

class HyperCLOVAClient(BaseLLMClient):

    
    def __init__(self, api_key: str, endpoint: str, search_client=None):
        super().__init__(api_key, search_client)
        self.endpoint = endpoint
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
    
    def chat(self, messages: List[Dict], tools=None, tool_choice=None):

        try:
            # Actual API call
            payload = {
                "messages": messages,
                "maxTokens": 4000,  # HyperCLOVA uses maxTokens
                "temperature": 0.7,
                "topP": 0.8,
                "repeatPenalty": 1.2,
                "stopBefore": [],
                "includeAiFilters": True
            }
            
            if tools and self.search_client:
                payload["tools"] = tools
                payload["tool_choice"] = tool_choice or "auto"
            
            response = requests.post(
                self.endpoint,
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"🔍 HyperCLOVA response structure: {result}")
                # Extract based on HyperCLOVA response structure
                if 'result' in result and 'message' in result['result']:
                    # HyperCLOVA X response structure
                    content = result['result']['message']['content']
                elif 'choices' in result:
                    # OpenAI compatible structure
                    content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
                else:
                    # Other structures
                    content = str(result)
                print(f"✅ HyperCLOVA response extracted: {content[:100]}...")
                return MockResponse(content)
            else:
                print(f"❌ HyperCLOVA API error: {response.status_code}")
                return MockResponse("API call failed")
                
        except Exception as e:
            print(f"❌ HyperCLOVA client error: {e}")
            return MockResponse(f"Error: {str(e)}")

class GeminiClient(BaseLLMClient):

    
    def __init__(self, api_key: str, search_client=None):
        super().__init__(api_key, search_client)
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
    
    def chat(self, messages: List[Dict], tools=None, tool_choice=None):

        max_retries = 3
        retry_delay = 2  # seconds
        
        for attempt in range(max_retries):
            try:
                # Convert messages to Gemini format (remove system role)
                contents = []
                for msg in messages:
                    if msg.get("role") == "system":
                        # Convert system role to user role
                        contents.append({
                            "role": "user",
                            "parts": [{"text": f"System instruction: {msg.get('content', '')}"}]
                        })
                    elif msg.get("role") in ["user", "assistant"]:
                        contents.append({
                            "role": msg.get("role"),
                            "parts": [{"text": msg.get("content", "")}]
                        })
                
                payload = {
                    "contents": contents,
                    "generationConfig": {
                        "maxOutputTokens": 2000,
                        "temperature": 0.7
                    }
                }
                
                # Function Calling support
                if tools:
                    # Convert to Gemini format
                    function_declarations = []
                    for tool in tools:
                        if tool.get("type") == "function":
                            function_declarations.append(tool["function"])
                    
                    if function_declarations:
                        payload["tools"] = [{
                            "functionDeclarations": function_declarations
                        }]
                
                print(f"🔗 Gemini API call (attempt {attempt + 1}/{max_retries}): {self.base_url}")
                print(f"🔧 Function Calling setup: tools={tools is not None}, tool_choice={tool_choice}")
                response = requests.post(
                    f"{self.base_url}?key={self.api_key}",
                    json=payload,
                    timeout=30
                )
                
                print(f"📊 Gemini response status: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    content = result.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                    print(f"✅ Gemini response success: {content[:100]}...")
                    return MockResponse(content)
                elif response.status_code == 503:
                    error_detail = response.text
                    print(f"⚠️ Gemini server overload (attempt {attempt + 1}/{max_retries}): {error_detail}")
                    if attempt < max_retries - 1:
                        print(f"⏳ Retrying in {retry_delay} seconds...")
                        time.sleep(retry_delay)
                        retry_delay *= 2
                        continue
                    else:
                        print(f"❌ Maximum retry attempts exceeded")
                        return MockResponse("Response failed due to server overload")
                else:
                    error_detail = response.text
                    print(f"❌ Gemini API error: {response.status_code} - {error_detail}")
                    return MockResponse(f"API call failed: {response.status_code}")
                    
            except Exception as e:
                print(f"❌ Gemini client error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    print(f"⏳ Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                    continue
                else:
                    return MockResponse(f"Error: {str(e)}")
        
        return MockResponse("Maximum retry attempts exceeded")

class OpenAIClient(BaseLLMClient):

    
    def __init__(self, api_key: str, search_client=None):
        super().__init__(api_key, search_client)
        openai.api_key = api_key
    
    def chat(self, messages: List[Dict], tools=None, tool_choice=None):

        try:
            kwargs = {
                "model": "gpt-3.5-turbo",
                "messages": messages,
                "max_tokens": 2000,
                "temperature": 0.7
            }
            
            # Function Calling support
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = tool_choice or "auto"
            
            response = openai.ChatCompletion.create(**kwargs)
            return MockResponse(response.choices[0].message.content)
            
        except Exception as e:
            print(f"❌ OpenAI client error: {e}")
            return MockResponse(f"Error: {str(e)}")

class MockResponse:

    def __init__(self, content: str):
        self.choices = [MockChoice(content)]
    
    def __json__(self):
        return {"choices": [{"message": {"content": self.choices[0].content}}]}

class MockChoice:
    def __init__(self, content: str):
        self.message = MockMessage(content)

class MockMessage:
    def __init__(self, content: str):
        self.content = content 