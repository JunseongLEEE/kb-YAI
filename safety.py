
from agents import Agent

class SafetyFilter:
    def __init__(self, client, prompts: dict):
        self.client = client
        self.prompts = prompts
        self.safety_input_agent = None
        self.safety_output_agent = None
        
        # Initialize Safety agents
        if "safety_input" in prompts:
            self.safety_input_agent = Agent("Safety_Input", client, prompts['safety_input'])
        if "safety_output" in prompts:
            self.safety_output_agent = Agent("Safety_Output", client, prompts['safety_output'])
    
    def check_input_safety(self, user_query: str) -> bool:

        print("--- Input safety check ---")
        
        if not self.safety_input_agent:
            print("⚠️ Safety Input agent not configured. Skipping check.")
            return True
        
        try:
            is_safe_query = self.safety_input_agent.invoke(user_query)
            print(f"🔍 Safety check result: {is_safe_query}")
            
            if "true" in is_safe_query.lower():
                print("✅ Detected finance-related query. Starting AI debate.")
                return True
            else:
                print("❌ Non-finance query detected. Terminating process.")
                return False
                
        except Exception as e:
            print(f"❌ Error during safety check: {e}")
            print("⚠️ Skipping safety check due to error.")
            return True
    
    def check_output_safety(self, final_report: str) -> bool:

        print("--- Output safety check ---")
        
        if not self.safety_output_agent:
            print("⚠️ Safety Output agent not configured. Skipping check.")
            return True
        
        try:
            validation_result = self.safety_output_agent.invoke(final_report)
            print(f"🔍 Safety check result: {validation_result}")
            
            if "No issues" in validation_result:
                print("✅ Output passed safety check. Proceeding to publish final report.")
                return True
            else:
                print("❌ Output did not pass safety check.")
                print(f"Issues: {validation_result}")
                return False
                
        except Exception as e:
            print(f"❌ Error during safety check: {e}")
            print("⚠️ Skipping safety check due to error.")
            return True 