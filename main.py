import os
import yaml
import argparse
from dotenv import load_dotenv
from llm_clients import HyperCLOVAClient, GeminiClient, OpenAIClient
from config import DEBATE_CONFIG, AGENTS
from search_tool import GoogleCustomSearchClient, SearchTool
from agents import Agent, Orchestrator
from debate_system import DebateSystem
from safety import SafetyFilter

def load_prompts(file_path="prompts.yaml") -> dict:

    script_dir = os.path.dirname(os.path.abspath(__file__))
    prompts_path = os.path.join(script_dir, file_path)
    
    if not os.path.exists(prompts_path):
        parent_dir = os.path.dirname(script_dir)
        prompts_path = os.path.join(parent_dir, file_path)
    
    try:
        with open(prompts_path, 'r', encoding='utf-8') as f:
            prompts = yaml.safe_load(f)
        print(f"✅ Prompts loaded: {prompts_path}")
        return prompts
    except FileNotFoundError:
        print(f"❌ Cannot find prompts.yaml file: {prompts_path}")
        print("Using default prompts.")
        return get_default_prompts()

def get_default_prompts() -> dict:

    return {
        "analyst": "You are a securities analyst. Provide professional and objective analysis on stock investment-related questions. Always respond in JSON format.",
        
        "strategist": "You are a strategy analyst. Provide in-depth analysis on investment strategies and market trends. Always respond in JSON format.",
        
        "quant": "You are a quant analyst. Provide numerical analysis and data-driven investment opinions. Always respond in JSON format.",
        
        "orchestrator": "You are the orchestrator of the securities analysis debate. Synthesize the entire debate into a comprehensive research report.",
        
        "safety_input": "You are an input safety inspector. Determine if the user's question is related to securities/finance. Respond with \"true\" if related to securities, otherwise \"false\".",
        
        "safety_output": "You are an output safety inspector. Check if there are any issues with the final report. Respond with \"No issues\" if there are none."
    }

def create_agents(client, prompts: dict) -> dict:

    agents = {}
    
    agent_mapping = {
        "Analyst": "analyst",
        "Strategist": "strategist", 
        "Quant": "quant"
    }
    
    for agent_id, prompt_key in agent_mapping.items():
        if prompt_key in prompts:
            agents[agent_id] = Agent(agent_id, client, prompts[prompt_key])
            print(f"✅ {agent_id} agent created")
        else:
            print(f"⚠️ Cannot find {prompt_key} prompt.")
    
    return agents

def create_orchestrator(client, prompts: dict) -> Orchestrator:

    if "orchestrator" in prompts:
        return Orchestrator(client, prompts["orchestrator"])
    else:
        default_prompt = "You are the orchestrator and final report writer of the securities analysis debate. Synthesize the entire debate into a comprehensive research report."
        return Orchestrator(client, default_prompt)

def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["hyperclova", "gemini", "openai"], default="hyperclova")
    parser.add_argument("--query", type=str, default=None, help="Enter the query (question) to analyze.")
    parser.add_argument("--config", type=str, default=None, help="Configuration file path")
    parser.add_argument("--disable-safety", action="store_true", help="Disable safety checks")
    args = parser.parse_args()
    
    prompts = load_prompts()
    
    if args.query:
        user_query = args.query
    else:
        user_query = input("Enter the query (question) to analyze: ")
    
    if args.model == "hyperclova":
        print("🔧 Initializing HyperCLOVA client...")
        api_key = os.getenv("HYPERCLOVA_API_KEY")
        endpoint = os.getenv("HYPERCLOVA_ENDPOINT")
        google_api_key = os.getenv("GOOGLE_API_KEY")
        search_engine_id = os.getenv("GOOGLE_CUSTOM_SEARCH_ENGINE_ID")
        
        if not (api_key and endpoint):
            print("⚠️ Missing HyperCLOVA API environment variables, using Mock client.")
            api_key = "mock_key"
            endpoint = "mock_endpoint"
            google_api_key = "mock_google_key"
            search_engine_id = "mock_engine_id"
        
        search_client = GoogleCustomSearchClient(google_api_key, search_engine_id)
        search_tool = SearchTool(search_client)
        
        client = HyperCLOVAClient(api_key, endpoint, search_client)
        
    elif args.model == "gemini":
        print("🔧 Initializing Gemini client...")
        gemini_key = os.getenv("GEMINI_API_KEY")
        google_api_key = os.getenv("GOOGLE_API_KEY")
        search_engine_id = os.getenv("GOOGLE_CUSTOM_SEARCH_ENGINE_ID")
        
        if not gemini_key:
            print("⚠️ Missing Gemini API environment variables, using Mock client.")
            gemini_key = "mock_gemini_key"
            google_api_key = "mock_google_key"
            search_engine_id = "mock_engine_id"
        
        search_client = GoogleCustomSearchClient(google_api_key, search_engine_id)
        search_tool = SearchTool(search_client)
        
        client = GeminiClient(gemini_key, search_client)
        
    elif args.model == "openai":
        print("🔧 Initializing OpenAI client...")
        openai_key = os.getenv("OPENAI_API_KEY")
        google_api_key = os.getenv("GOOGLE_API_KEY")
        search_engine_id = os.getenv("GOOGLE_CUSTOM_SEARCH_ENGINE_ID")
        
        if not openai_key:
            print("⚠️ Missing OpenAI API environment variables, using Mock client.")
            openai_key = "mock_openai_key"
            google_api_key = "mock_google_key"
            search_engine_id = "mock_engine_id"
        
        search_client = GoogleCustomSearchClient(google_api_key, search_engine_id)
        search_tool = SearchTool(search_client)
        
        client = OpenAIClient(openai_key, search_client)
        
    else:
        print("[ERROR] Unsupported model.")
        return
    
    safety_filter = SafetyFilter(client, prompts)
    
    if not args.disable_safety:
        if not safety_filter.check_input_safety(user_query):
            print("❌ Failed to pass safety check. Terminating process.")
            return
    else:
        print("⚠️ Safety check is disabled.")
    
    agents = create_agents(client, prompts)
    if not agents:
        print("[ERROR] Failed to create agents.")
        return
    
    orchestrator = create_orchestrator(client, prompts)
    
    config = DEBATE_CONFIG
    if args.config:
        pass
    
    debate_system = DebateSystem(
        topic=user_query,
        agents=agents,
        search_tool=search_tool,
        orchestrator=orchestrator,
        config=config
    )
    
    print("🚀 Starting Reddit-style debate system")
    debate_system.start_debate()
    
    if not args.disable_safety:
        try:
            with open("final_report.txt", "r", encoding="utf-8") as f:
                final_report = f.read()
            
            if not safety_filter.check_output_safety(final_report):
                print("❌ Failed to pass output safety check.")
                print("⚠️ There may be issues with the final report.")
            else:
                print("✅ Passed output safety check.")
                
        except FileNotFoundError:
            print("⚠️ Cannot find final_report.txt file.")
        except Exception as e:
            print(f"❌ Error during output safety check: {e}")

if __name__ == "__main__":
    main() 