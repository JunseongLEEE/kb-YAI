import eventlet
eventlet.monkey_patch()

from flask import Flask, render_template, request, jsonify, session, send_file
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
import threading
import time
import json
import os
import sys
from dotenv import load_dotenv
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

# Load .env file
load_dotenv()

# Absolute imports
from debate_system import DebateSystem
from agents import Agent, Orchestrator
from search_tool import GoogleCustomSearchClient, SearchTool
from llm_clients import HyperCLOVAClient, GeminiClient, OpenAIClient
from safety import SafetyFilter
from config import DEBATE_CONFIG
import yaml

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET_KEY', 'your-secret-key-here')
CORS(app)
socketio = SocketIO(
    app, 
    cors_allowed_origins="*", 
    async_mode='eventlet', 
    allow_eio3=True,
    logger=False,
    engineio_logger=False,
    ping_timeout=60,
    ping_interval=25,
    transports=['polling', 'websocket'],
    cors_credentials=True
)

active_debates = {}

def create_llm_client(model_type: str):

    if model_type == "hyperclova":
        api_key = os.getenv('HYPERCLOVA_API_KEY')
        endpoint = os.getenv('HYPERCLOVA_ENDPOINT')
        
        if not api_key:
            raise ValueError("HyperCLOVA API key is not set. Set HYPERCLOVA_API_KEY in your .env.")
        if not endpoint:
            raise ValueError("HyperCLOVA endpoint is not set. Set HYPERCLOVA_ENDPOINT in your .env.")
        
        print("✅ HyperCLOVA client created")
        return HyperCLOVAClient(api_key, endpoint)
        
    elif model_type == "gemini":
        api_key = os.getenv('GEMINI_API_KEY')
        
        if not api_key:
            raise ValueError("Gemini API key is not set. Set GEMINI_API_KEY in your .env.")
        
        print("✅ Gemini client created")
        return GeminiClient(api_key)
        
    elif model_type == "openai":
        api_key = os.getenv('OPENAI_API_KEY')
        
        if not api_key:
            raise ValueError("OpenAI API key is not set. Set OPENAI_API_KEY in your .env.")
        
        print("✅ OpenAI client created")
        return OpenAIClient(api_key)
    
    else:
        print("❌ Unsupported model type. Falling back to HyperCLOVA.")
        return create_llm_client("hyperclova")

def load_prompts():
    try:
        prompts_path = os.path.join(os.path.dirname(current_dir), "prompts.yaml")
        with open(prompts_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        print("⚠️ prompts.yaml not found; using default prompts.")
        return {
            "analyst": "You are a securities analyst.",
            "strategist": "You are a strategy analyst.",
            "quant": "You are a quant analyst.",
            "orchestrator": "You are the orchestrator of the securities analysis debate."
        }

def create_agents(client, prompts: dict) -> dict:

    agents = {}
    agent_configs = {
        "Analyst": "analyst",
        "Strategist": "strategist", 
        "Quant": "quant"
    }
    
    for agent_name, prompt_key in agent_configs.items():
        if prompt_key in prompts:
            agents[agent_name] = Agent(agent_name, client, prompts[prompt_key])
        else:
            # Create with default prompt
            agents[agent_name] = Agent(agent_name, client, f"You are {agent_name}.")
    
    return agents

def create_orchestrator(client, prompts: dict) -> Orchestrator:

    orchestrator_prompt = prompts.get("orchestrator", "You are the orchestrator of the debate.")
    return Orchestrator(client, orchestrator_prompt)

class WebDebateSystem(DebateSystem):

    
    def __init__(self, topic: str, agents: dict, search_tool, orchestrator: Orchestrator, debate_id: str, config: dict = None):
        super().__init__(topic, agents, search_tool, orchestrator, config)
        self.debate_id = debate_id
    
    def _process_next_event(self, event: dict):

        event_type = event['event_type']
        
        if event_type == 'COMMENT_POSTED':
            # Send comment event
            comment_data = event.get('payload', event)
            
            try:
                socketio.emit('new_comment', {
                    'debate_id': self.debate_id,
                    'comment': comment_data
                }, room=self.debate_id)
                print(f"✅ Comment sent: {comment_data.get('author_id', 'Unknown')}")
            except Exception as e:
                print(f"❌ Failed to send comment: {e}")
            
        elif event_type == 'NO_ACTION_TAKEN':
            # Send NO_ACTION event
            socketio.emit('no_action', {
                'debate_id': self.debate_id,
                'agent_id': event.get('agent_id', 'Unknown'),
                'count': self.state.get('consecutive_no_actions', 0)
            }, room=self.debate_id)
            print(f"📤 NO_ACTION event sent: {event.get('agent_id', 'Unknown')}")
            
        elif event_type == 'EVALUATION_SAVED':
            # Send evaluation event
            socketio.emit('new_evaluation', {
                'debate_id': self.debate_id,
                'comment_id': event.get('comment_id'),
                'evaluator_id': event.get('evaluator_id'),
                'evaluation_tag': event.get('evaluation_tag')
            }, room=self.debate_id)
            print(f"📤 Evaluation event sent: {event.get('evaluator_id')} → {event.get('evaluation_tag')}")
            
        elif event_type == 'ORCHESTRATOR_INTERVENTION':
            # Send moderation event
            intervention_data = event.get('payload', {})
            socketio.emit('moderation_intervention', {
                'debate_id': self.debate_id,
                'intervention_type': intervention_data.get('type'),
                'intervention': intervention_data
            }, room=self.debate_id)
            print(f"📤 Moderation event sent: {intervention_data.get('type')}")
            
        elif event_type == 'DEBATE_ENDED':
            # Send debate end event
            debate_data = self._collect_debate_data()
            final_report = self.orchestrator.generate_final_report(debate_data)
            statistics = self.state['db_manager'].get_debate_statistics(self.state['thread_id'])
            
            socketio.emit('debate_ended', {
                'debate_id': self.debate_id,
                'final_report': final_report,
                'statistics': statistics
            }, room=self.debate_id)
            print(f"📤 Debate end event sent")
        
        # Call parent class event handler
        super()._process_next_event(event)
    
    def _end_debate(self):

        print("🏁 Debate ended")
        
        # Generate final report
        debate_data = self._collect_debate_data()
        final_report = self.orchestrator.generate_final_report(debate_data)
        
        # Save results
        self._save_final_results(final_report)
        
        # Emit debate end event via SocketIO
        statistics = self.state['db_manager'].get_debate_statistics(self.state['thread_id'])
        socketio.emit('debate_ended', {
            'final_report': final_report,
            'statistics': statistics,
            'debate_id': self.debate_id
        }, room=self.debate_id)
        
        self.state['is_running'] = False

@app.route('/')
def index():

    return render_template('index.html')

@app.route('/start_debate', methods=['POST'])
def start_debate():

    data = request.get_json()
    topic = data.get('topic', '')
    model_type = data.get('model_type', 'hyperclova')  # default is hyperclova
    
    if not topic:
        return jsonify({'error': 'Please enter a debate topic.'}), 400
    
    # Generate debate ID
    debate_id = f"debate_{int(time.time())}"
    
    try:
        # Load prompts
        prompts = load_prompts()
        
        # Create client with selected model
        client = create_llm_client(model_type)
        
        # Create search tool
        search_api_key = os.getenv('GOOGLE_API_KEY', 'mock_key')
        search_engine_id = os.getenv('GOOGLE_CUSTOM_SEARCH_ENGINE_ID', 'mock_cx')
        
        print(f"🔍 Search tool configuration:")
        print(f"   - API Key: {'real key' if search_api_key != 'mock_key' else 'mock_key'}")
        print(f"   - Engine ID: {'real id' if search_engine_id != 'mock_cx' else 'mock_cx'}")
        
        if search_api_key == 'mock_key' or search_engine_id == 'mock_cx':
            print("⚠️ Real Google API key is not set. Function Calling will work but actual search is limited.")
            print("   Set GOOGLE_API_KEY and GOOGLE_CUSTOM_SEARCH_ENGINE_ID in your .env file.")
        
        search_client = GoogleCustomSearchClient(search_api_key, search_engine_id)
        search_tool = SearchTool(search_client)
        
        # Create agents
        agents = create_agents(client, prompts)
        
        # Create orchestrator
        orchestrator = create_orchestrator(client, prompts)
        
        # Create web debate system
        debate_system = WebDebateSystem(
            topic=topic,
            agents=agents,
            search_tool=search_tool,
            orchestrator=orchestrator,
            debate_id=debate_id,
            config=DEBATE_CONFIG
        )
        
        # Run debate in separate thread
        def run_debate():
            try:
                debate_system.start_debate()
            except Exception as e:
                print(f"❌ Error during debate execution: {e}")
                socketio.emit('debate_error', {
                    'error': str(e),
                    'debate_id': debate_id
                }, room=debate_id)
        
        thread = threading.Thread(target=run_debate)
        thread.daemon = True
        thread.start()
        
        # Add to active debates
        active_debates[debate_id] = debate_system
        
        return jsonify({
            'success': True,
            'debate_id': debate_id,
            'model_type': model_type,
            'message': f'Debate started! (model: {model_type})'
        })
        
    except Exception as e:
        print(f"❌ Error while starting debate: {e}")
        return jsonify({'error': f'An error occurred while starting the debate: {str(e)}'}), 500

@app.route('/debate/<debate_id>')
def debate_page(debate_id):

    if debate_id not in active_debates:
        return "Debate not found.", 404
    
    debate_system = active_debates[debate_id]
    return render_template('debate.html', 
                         debate_id=debate_id, 
                         topic=debate_system.topic)

@app.route('/api/debate/<debate_id>/comments')
def get_comments(debate_id):

    if debate_id not in active_debates:
        return jsonify({'error': 'Debate not found.'}), 404
    
    debate_system = active_debates[debate_id]
    comments = debate_system.state['db_manager'].get_full_thread_by_id(debate_system.state['thread_id'])
    
    return jsonify({'comments': comments})

@app.route('/api/report/<debate_id>')
def download_report(debate_id):

    if debate_id not in active_debates:
        return jsonify({'error': 'Debate not found.'}), 404
    
    debate_system = active_debates[debate_id]
    
    try:
        # Generate final report
        debate_data = debate_system._collect_debate_data()
        final_report = debate_system.orchestrator.generate_final_report(debate_data)
        
        # Save file
        filename = f"final_report_{debate_id}_{int(time.time())}.txt"
        filepath = os.path.join(os.getcwd(), filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"Topic: {debate_system.topic}\n")
            f.write(f"Debate ID: {debate_id}\n")
            f.write(f"Created at: {datetime.now().isoformat()}\n")
            f.write("=" * 50 + "\n\n")
            f.write(final_report)
        
        return send_file(filepath, as_attachment=True, download_name=filename)
        
    except Exception as e:
        return jsonify({'error': f'Error generating report: {str(e)}'}), 500

@app.route('/api/csv/<debate_id>')
def download_csv(debate_id):

    if debate_id not in active_debates:
        return jsonify({'error': 'Debate not found.'}), 404
    
    debate_system = active_debates[debate_id]
    
    try:
        # Collect debate data
        comments = debate_system.state['db_manager'].get_full_thread_by_id(debate_system.state['thread_id'])
        statistics = debate_system.state['db_manager'].get_debate_statistics(debate_system.state['thread_id'])
        
        # Generate CSV
        filename = f"debate_data_{debate_id}_{int(time.time())}.csv"
        filepath = os.path.join(os.getcwd(), filename)
        
        with open(filepath, 'w', encoding='utf-8', newline='') as f:
            import csv
            writer = csv.writer(f)
            writer.writerow(['comment_id', 'author_id', 'action_tag', 'content', 'parent_id', 'timestamp', 'evaluation_tags'])
            
            for comment in comments:
                evaluation_tags = ';'.join([f"{k}:{v}" for k, v in comment.get('evaluation_tags', {}).items()])
                writer.writerow([
                    comment.get('comment_id', ''),
                    comment.get('author_id', ''),
                    comment.get('action_tag', ''),
                    comment.get('content', ''),
                    comment.get('parent_id', ''),
                    comment.get('timestamp', ''),
                    evaluation_tags
                ])
        
        return send_file(filepath, as_attachment=True, download_name=filename)
        
    except Exception as e:
        return jsonify({'error': f'Error generating CSV: {str(e)}'}), 500

@app.route('/api/json/<debate_id>')
def download_json(debate_id):

    if debate_id not in active_debates:
        return jsonify({'error': 'Debate not found.'}), 404
    
    debate_system = active_debates[debate_id]
    
    try:
        # Collect debate data
        debate_data = debate_system._collect_debate_data()
        
        # Generate JSON file
        filename = f"debate_data_{debate_id}_{int(time.time())}.json"
        filepath = os.path.join(os.getcwd(), filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            import json
            json.dump(debate_data, f, ensure_ascii=False, indent=2)
        
        return send_file(filepath, as_attachment=True, download_name=filename)
        
    except Exception as e:
        return jsonify({'error': f'Error generating JSON: {str(e)}'}), 500

@app.route('/api/update_prompts', methods=['POST'])
def update_prompts():

    try:
        data = request.get_json()
        debate_id = data.get('debate_id')
        prompts = data.get('prompts', {})
        
        if debate_id not in active_debates:
            return jsonify({'error': 'Debate not found.'}), 404
        
        debate_system = active_debates[debate_id]
        
        # Update agent prompts
        for agent_id, agent in debate_system.state['agents'].items():
            if agent_id.lower() in prompts:
                agent.system_prompt = prompts[agent_id.lower()]
                print(f"✅ {agent_id} prompt update completed")
        
        return jsonify({'success': True, 'message': 'Prompts have been successfully updated.'})
        
    except Exception as e:
        return jsonify({'error': f'Error updating prompts: {str(e)}'}), 500

@socketio.on('join_debate')
def on_join_debate(data):

    debate_id = data.get('debate_id')
    if debate_id:
        join_room(debate_id)
        print(f"👥 User joined debate {debate_id}")

@socketio.on('leave_debate')
def on_leave_debate(data):

    debate_id = data.get('debate_id')
    if debate_id:
        leave_room(debate_id)
        print(f"👋 User left debate {debate_id}")

if __name__ == '__main__':
    print("🌐 Starting web application...")
    print("📱 Access via browser at http://localhost:8003")
    print("🤖 Supported models: hyperclova, gemini, openai")
    socketio.run(app, debug=True, host='0.0.0.0', port=8003) 