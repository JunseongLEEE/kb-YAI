import json
import re
import time
from datetime import datetime
from typing import Any, Dict, Optional

class Agent:
    def __init__(self, name: str, client: Any, system_prompt: str):
        self.name = name
        self.client = client
        self.system_prompt = system_prompt
    
    def invoke(self, prompt: str, search_tool=None) -> dict:
        print(f"🤖 {self.name} invoked")
        
        if search_tool:
            tools = [search_tool.get_function_schema()]
            tool_choice = "auto"
            print(f"🔍 {self.name} search tool configured")
        else:
            tools = None
            tool_choice = None
            print(f"⚠️ {self.name} no search tool")
        
        try:
            print(f"🔧 {self.name} Function Calling setup:")
            print(f"   - tools: {tools}")
            print(f"   - tool_choice: {tool_choice}")
            
            response = self.client.chat(
                messages=[{"role": "system", "content": self.system_prompt},
                         {"role": "user", "content": prompt}],
                tools=tools,
                tool_choice=tool_choice
            )
            
            if hasattr(response, 'choices') and response.choices:
                message = response.choices[0].message
                
                if hasattr(message, 'tool_calls') and message.tool_calls:
                    print(f"🔧 {self.name} Function Calling detected: {len(message.tool_calls)} calls")
                    tool_results = []
                    
                    for tool_call in message.tool_calls:
                        if tool_call.function.name == "search":
                            print(f"🔍 {self.name} executing search: {json.loads(tool_call.function.arguments).get('query', '')}")
                            search_result = search_tool.execute_search(
                                json.loads(tool_call.function.arguments)
                            )
                            tool_results.append({
                                "tool_call_id": tool_call.id,
                                "role": "tool",
                                "name": "search",
                                "content": search_result
                            })
                    
                    extended_messages = [
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": prompt},
                        message
                    ] + tool_results
                    
                    final_response = self.client.chat(messages=extended_messages)
                    return self._parse_response(final_response)
                
                return self._parse_response(response)
            
            return {"action": "<ERROR>", "content": "Response parsing failed"}
            
        except Exception as e:
            print(f"❌ {self.name} invocation error: {e}")
            return {"action": "<ERROR>", "content": str(e)}
    
    def _parse_response(self, response) -> dict:
        try:
            content = response.choices[0].message.content
            print(f"📝 Original response: {content[:100]}...")
            
            json_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
            match = re.search(json_pattern, content, re.DOTALL)
            
            if match:
                json_str = match.group(1)
                parsed = json.loads(json_str)
                print(f"✅ JSON parsing success: {parsed.get('action', 'TEXT')}")
                return parsed
            
            json_pattern = r'\{.*?\}'
            match = re.search(json_pattern, content, re.DOTALL)
            
            if match:
                json_str = match.group(0)
                parsed = json.loads(json_str)
                print(f"✅ General JSON parsing success: {parsed.get('action', 'TEXT')}")
                return parsed
            
            print(f"⚠️ No JSON, processing as text: {content[:50]}...")
            return {
                "action": "[CLAIM]", 
                "content": content,
                "reason": "Response is text, not JSON"
            }
            
        except Exception as e:
            print(f"❌ Response parsing error: {e}")
            return {
                "action": "[CLAIM]", 
                "content": "Error occurred during response processing.",
                "error": str(e)
            }

class Orchestrator:
    def __init__(self, client: Any, system_prompt: str):
        self.client = client
        self.system_prompt = system_prompt
        
        self.comments_since_intervention = 0
        self.last_intervention_type = None
        self.quality_warnings = []
        self.agent_feedback_history = {}
    
    def invoke(self, prompt: str) -> dict:
        print(f"🤖 Orchestrator invoked")
        try:
            response = self.client.chat(
                messages=[{"role": "system", "content": self.system_prompt},
                         {"role": "user", "content": prompt}]
            )
            return Agent._parse_response(self, response)
        except Exception as e:
            print(f"❌ Orchestrator invocation error: {e}")
            return {"action": "<ERROR>", "content": str(e)}
    
    def generate_final_report(self, debate_data: dict) -> str:
        prompt = self._create_final_report_prompt(debate_data)
        
        try:
            response = self.client.chat(
                messages=[{"role": "system", "content": self.system_prompt},
                         {"role": "user", "content": prompt}]
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            print(f"❌ Final report generation error: {e}")
            return f"Report generation failed: {e}"
    
    def analyze_intervention_timing(self, recent_comments: list, thread_id: str) -> dict:
        print(f"🔍 Orchestrator: Starting intervention timing analysis ({len(recent_comments)} comments)")
        
        intervention_signals = {
            "immediate": 0,
            "quick": 0,
            "regular": 0
        }
        
        reply_comments = [c for c in recent_comments if c.get('parent_id')]
        
        if not reply_comments:
            print("🚫 No intervention signals: no replies")
            return intervention_signals
        
        total_score = 0
        for comment in reply_comments:
            score = 0
            content = comment.get('content', '').lower()
            
            if any(phrase in content for phrase in ['expected', 'predicted', 'likely']):
                if not any(phrase in content for phrase in ['data', 'statistics', 'analysis', 'survey', 'report']):
                    score += 2
            
            if any(phrase in content for phrase in ['agree', 'correct', 'right']):
                if len(content) < 100:
                    score += 1
            
            if any(phrase in content for phrase in ['different topic', 'another perspective', 'new discussion']):
                score += 3
            
            if any(phrase in content for phrase in ['latest information', 'recent data', 'current situation']):
                score += 1
            
            if len(content) < 50:
                score += 2
            
            if any(phrase in content for phrase in ['original topic', 'key issue', 'important point']):
                score += 2
            
            if any(phrase in content for phrase in ['repetition', 'same content', 'already mentioned']):
                score += 2
            
            if len(reply_comments) >= 3:
                score += 1
            
            total_score += score
        
        if total_score >= 8:
            intervention_signals["immediate"] = 1
        elif total_score >= 5:
            intervention_signals["quick"] = 1
        elif total_score >= 3:
            intervention_signals["regular"] = 1
        
        print(f"📊 Intervention signal score: {total_score}")
        print(f"   - Immediate: {intervention_signals['immediate']}, Quick: {intervention_signals['quick']}, Regular: {intervention_signals['regular']}")
        
        return intervention_signals
    
    def generate_intervention_response(self, intervention_signals: dict, recent_comments: list) -> dict:
        responses = {
            "no_evidence": "{agent_name}, you stated '{claim}' but there is no concrete evidence. Please search the following to provide accurate evidence:",
            "endless_loop": "Repetitive rebuttals of the same content are continuing. Please approach with a new perspective or evidence.",
            "reply_pattern": "Replies are coming out consecutively. For diversity in the discussion, please write a new comment providing a new perspective or information.",
            "repetitive_reply_pattern": "Similar replies are being repeated. Try expanding the discussion with new evidence, rebuttals, or different perspectives.",
            "stagnant_thread": "The discussion is continuing in one thread only. Please present other issues or perspectives.",
            "shallow_discussion": "Only top-level comments are coming out continuously. Deepen the discussion with in-depth replies on each point.",
            "search_required": "{agent_name}, latest information on '{topic}' is needed. Please search with the following keywords:",
            "quality_improvement": "To improve the quality of the discussion, please consider the following:\n- Present concrete data\n- Specify sources\n- Directly quote the opinions of others"
        }
        intervention_data = {
            "type": None,
            "message": "",
            "target_agents": [],
            "search_keywords": [],
            "next_topic": None,
            "reason": None,
            "orchestrator_comment": None,
            "parent_id": None,
            "target_comment_id": None,
            "action_tag": None
        }
        signal = None
        signal_type = None
        if intervention_signals["regular"]:
            signal = intervention_signals["regular"][0]
            signal_type = signal['type']
            intervention_data["type"] = "REGULAR"
            if signal_type == 'quality_check_needed':
                intervention_data["message"] = responses["quality_improvement"]
                intervention_data["target_agents"] = self._get_recent_speakers(recent_comments, 3)
                intervention_data["reason"] = f"Quality check needed (comment count: {signal.get('comment_count', 0)})"
                intervention_data["parent_id"] = None
                intervention_data["action_tag"] = "[INTERVENTION:NEW_COMMENT]"
        elif intervention_signals["immediate"]:
            signal = intervention_signals["immediate"][0]
            signal_type = signal['type']
            intervention_data["type"] = "IMMEDIATE"
            if signal_type == 'factual_claim_without_evidence':
                agent_name = signal['agent']
                claim = signal['content']
                intervention_data["message"] = responses["no_evidence"].format(
                    agent_name=agent_name, 
                    claim=claim
                )
                intervention_data["target_agents"] = [agent_name]
                intervention_data["reason"] = "Detected factual claim without evidence"
                intervention_data["parent_id"] = signal.get('comment_id')
                intervention_data["action_tag"] = "[INTERVENTION:REPLY]"
            elif signal_type == 'personal_attack':
                agent_name = signal['agent']
                intervention_data["message"] = f"{agent_name}, your statement contains a personal attack. Please maintain decorum."
                intervention_data["target_agents"] = [agent_name]
                intervention_data["reason"] = "Detected personal attack"
                intervention_data["parent_id"] = signal.get('comment_id')
                intervention_data["action_tag"] = "[INTERVENTION:REPLY]"
            elif signal_type == 'complete_offtopic':
                agent_name = signal['agent']
                intervention_data["message"] = f"{agent_name}, your statement is not related to the discussion topic. Please focus on the topic."
                intervention_data["target_agents"] = [agent_name]
                intervention_data["reason"] = "Detected off-topic"
                intervention_data["parent_id"] = signal.get('comment_id')
                intervention_data["action_tag"] = "[INTERVENTION:REPLY]"
        elif intervention_signals["quick"]:
            signal = intervention_signals["quick"][0]
            signal_type = signal['type']
            intervention_data["type"] = "QUICK"
            if signal_type == 'no_evidence_chain':
                intervention_data["message"] = responses["quality_improvement"]
                intervention_data["target_agents"] = self._get_recent_speakers(recent_comments, 3)
                intervention_data["reason"] = "Detected chain of claims without evidence"
                intervention_data["parent_id"] = recent_comments[-1].get('comment_id')
                intervention_data["action_tag"] = "[INTERVENTION:REPLY]"
            elif signal_type == 'repetitive_reply_pattern':
                intervention_data["message"] = responses["repetitive_reply_pattern"]
                intervention_data["target_agents"] = self._get_recent_speakers(recent_comments, 3)
                intervention_data["reason"] = "Detected repetitive reply pattern"
                intervention_data["parent_id"] = signal.get('comment_id')
                intervention_data["action_tag"] = "[INTERVENTION:REPLY]"
            elif signal_type == 'stagnant_thread':
                intervention_data["message"] = responses["stagnant_thread"]
                intervention_data["target_agents"] = self._get_recent_speakers(recent_comments, 3)
                intervention_data["reason"] = "Detected focus/stagnation in one thread"
                intervention_data["parent_id"] = signal.get('comment_id')
                intervention_data["action_tag"] = "[INTERVENTION:REPLY]"
            elif signal_type == 'shallow_discussion':
                intervention_data["message"] = responses["shallow_discussion"]
                intervention_data["target_agents"] = self._get_recent_speakers(recent_comments, 3)
                intervention_data["reason"] = "Detected shallow discussion"
                intervention_data["parent_id"] = None
                intervention_data["action_tag"] = "[INTERVENTION:NEW_COMMENT]"
            elif signal_type == 'search_required':
                topics = signal.get('topics', [])
                intervention_data["message"] = responses["search_required"].format(
                    agent_name="All participants",
                    topic=", ".join(topics)
                )
                intervention_data["search_keywords"] = topics
                intervention_data["target_agents"] = self._get_recent_speakers(recent_comments, 3)
                intervention_data["reason"] = "Search for latest information needed"
                intervention_data["parent_id"] = None
                intervention_data["action_tag"] = "[INTERVENTION:NEW_COMMENT]"
        
        if intervention_data["message"]:
            intervention_data["orchestrator_comment"] = {
                "comment_id": f"orc_{int(time.time() * 1000)}",
                "thread_id": None,
                "parent_id": intervention_data["parent_id"],
                "author_id": "Orchestrator",
                "content": intervention_data["message"],
                "action_tag": intervention_data["action_tag"],
                "reason": intervention_data["reason"]
            }
        return intervention_data
    
    def _check_immediate_intervention(self, recent_comments: list) -> list:
        signals = []
        
        if not recent_comments:
            return signals
        
        latest_comment = recent_comments[-1]
        content = latest_comment.get('content', '').lower()
        author = latest_comment.get('author_id', '')
        
        factual_keywords = ['100% certain', 'absolutely', 'completely right', 'definitely']
        if any(keyword in content for keyword in factual_keywords):
            signals.append({
                'type': 'factual_claim_without_evidence',
                'agent': author,
                'content': latest_comment.get('content', '')[:50] + '...'
            })
        
        attack_keywords = ['fool', 'stupid', 'ignorant', 'wrong', 'mistaken']
        if any(keyword in content for keyword in attack_keywords):
            signals.append({
                'type': 'personal_attack',
                'agent': author,
                'content': latest_comment.get('content', '')[:50] + '...'
            })
        
        if len(recent_comments) >= 2:
            prev_content = recent_comments[-2].get('content', '').lower()
            if len(set(content.split()) & set(prev_content.split())) < 2:
                signals.append({
                    'type': 'complete_offtopic',
                    'agent': author,
                    'content': latest_comment.get('content', '')[:50] + '...'
                })
        
        return signals
    
    def _check_quick_intervention(self, recent_comments: list) -> list:
        signals = []
        
        if len(recent_comments) < 3:
            return signals
        
        for c in recent_comments[-3:]:
            if c.get('parent_id') and c.get('parent_id', '').startswith('orc_'):
                return signals

        no_evidence_count = 0
        for comment in recent_comments[-3:]:
            content = comment.get('content', '').lower()
            evidence_keywords = ['evidence', 'data', 'statistics', 'figures', 'search', 'news', 'report']
            if not any(keyword in content for keyword in evidence_keywords):
                no_evidence_count += 1
        if no_evidence_count >= 2:
            signals.append({
                'type': 'no_evidence_chain',
                'agents': [c.get('author_id') for c in recent_comments[-3:]]
            })
        
        def _is_repetitive(comments):
            if len(comments) < 6:
                return False
            contents = [c.get('content', '').strip().lower() for c in comments[-6:]]
            short_agree_words = ["agree", "right", "approve", "correct", "same", "same here", "I agree"]
            short_count = sum(any(word in content for word in short_agree_words) or len(content) < 20 for content in contents)
            unique_contents = set(contents)
            if short_count >= 5 or len(unique_contents) <= 2:
                return True
            return False
        
        reply_comments = [c for c in recent_comments[-8:] if c.get('parent_id')]
        if _is_repetitive(reply_comments):
            signals.append({
                'type': 'repetitive_reply_pattern',
                'agents': [c.get('author_id') for c in reply_comments]
            })
        
        top_level_count = sum(1 for c in recent_comments[-10:] if not c.get('parent_id'))
        if top_level_count <= 1:
            signals.append({
                'type': 'stagnant_thread',
                'agents': [c.get('author_id') for c in recent_comments[-10:]]
            })
        
        if len(recent_comments) >= 8:
            top_level_count_8 = sum(1 for c in recent_comments[-8:] if not c.get('parent_id'))
            if top_level_count_8 >= 5:
                signals.append({
                    'type': 'shallow_discussion',
                    'agents': [c.get('author_id') for c in recent_comments[-8:]]
                })
        
        search_topics = self._detect_search_required(recent_comments)
        if search_topics:
            signals.append({
                'type': 'search_required',
                'topics': search_topics
            })
        
        return signals
    
    def _check_regular_intervention(self, recent_comments: list, thread_id: str) -> list:
        signals = []
        
        if len(recent_comments) >= 15:
            signals.append({
                'type': 'quality_check_needed',
                'comment_count': len(recent_comments)
            })
        
        return signals
    
    def _detect_endless_loop(self, comments: list) -> bool:
        if len(comments) < 4:
            return False
        
        recent_comments = comments[-6:]
        reply_count = 0
        new_comment_count = 0
        
        for comment in recent_comments:
            if comment.get('parent_id'):
                reply_count += 1
            else:
                new_comment_count += 1
        
        if reply_count >= 4 and new_comment_count <= 1:
            return True
        
        recent_contents = [c.get('content', '').lower() for c in comments[-4:]]
        common_words = set()
        
        for content in recent_contents:
            words = set(content.split())
            if not common_words:
                common_words = words
            else:
                common_words = common_words & words
        
        return len(common_words) > 5
    
    def _detect_search_required(self, comments: list) -> list:
        topics = []
        
        for comment in comments[-3:]:
            content = comment.get('content', '').lower()
            search_keywords = ['latest', 'recent', 'current', '2024', '2025', 'latest news', 'recent trends']
            if any(keyword in content for keyword in search_keywords):
                words = content.split()
                for word in words:
                    if len(word) > 2 and word not in topics:
                        topics.append(word)
        
        return topics[:3]
    
    def _get_recent_speakers(self, comments: list, count: int) -> list:
        speakers = []
        for comment in comments[-count:]:
            author = comment.get('author_id')
            if author and author not in speakers:
                speakers.append(author)
        return speakers
    
    def _create_final_report_prompt(self, debate_data: dict) -> str:
        return f"You are the final report writer.\n\n" \
               f"**Mission**: Synthesize the entire debate into a comprehensive research report.\n\n" \
               f"**Debate Data**:\n" \
               f"- Total comments/replies: {debate_data['comments']}\n" \
               f"- Evaluation tags: {debate_data['evaluations']}\n" \
               f"- Debate statistics: {debate_data['statistics']}\n\n" \
               f"**Report Structure**:\n" \
               f"1. Introduction: Background and key issues\n" \
               f"2. Main Body: Evidence and evaluation of each claim\n" \
               f"3. Conclusion: Overall opinion and investment strategy\n\n" \
               f"**Guidelines**:\n" \
               f"- Maintain an objective and professional tone\n" \
               f"- Clearly include key issues, evidence for each claim, points of agreement and disagreement\n" \
               f"- Reflect the reliability of claims using evaluation tags\n\n" \
               f"**Report**:" 