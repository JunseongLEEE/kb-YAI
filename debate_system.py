
import time
import csv
from datetime import datetime
from config import DEBATE_CONFIG
from db_manager import DatabaseManager
from agents import Orchestrator

class DebateSystem:
    def __init__(self, topic: str, agents: dict, search_tool, orchestrator: Orchestrator, config: dict = None):
        self.topic = topic
        self.orchestrator = orchestrator
        self.config = config or DEBATE_CONFIG
        self.state = {
            "thread_id": f"t_{int(time.time())}",
            "topic": topic,
            "turn_count": 0,
            "last_activity_time": time.time(),
            "consecutive_no_actions": 0,
            "agents": agents,
            "db_manager": DatabaseManager(),
            "search_tool": search_tool,
            "is_running": True
        }

    def start_debate(self):
        print(f"\nDebate started: {self.topic}")
        print(f"📊 Settings: Max {self.config['max_comments']} comments, {self.config['max_time_seconds']} seconds limit")
        round_count = 1
        
        while self.state['is_running']:
            print(f"\n===== [Round {round_count}] =====")
            
            if round_count == 1:
                self._run_topic_proposal_phase()
                self._run_topic_selection_phase()
                self._run_focused_discussion_phase()
            else:
                self._run_new_topic_phase()
                self._run_topic_selection_phase()
                self._run_focused_discussion_phase()
            
            while self.state['is_running']:
                if self._should_end_debate():
                    self._end_debate()
                    break

                round_should_end = self._run_moderation_phase()
                
                if round_should_end:
                    break
                else:
                    continue
            
            if not self.state['is_running']:
                break
                
            round_count += 1

    def _run_topic_proposal_phase(self):
        print("\n[Topic Proposal Phase] Each agent proposes a topic.")
        agents = self.state['agents']
        db_manager = self.state['db_manager']
        thread_id = self.state['thread_id']
        proposals = []
        for agent_id, agent in agents.items():
            prompt = f"Debate topic: {self.topic}\n\nWrite your first claim on this topic from your perspective. Respond in JSON format."
            response = agent.invoke(prompt, search_tool=self.state['search_tool'])
            content = response.get('content', '')
            action_tag = response.get('action', '[CLAIM]')
            
            comment_id = f"c_{int(time.time() * 1000)}_{agent_id}"
            comment = {
                "comment_id": comment_id,
                "thread_id": thread_id,
                "parent_id": None,
                "author_id": agent_id,
                "content": content,
                "action_tag": action_tag,
                "search_used": response.get('search_used', False),
                "search_query": response.get('search_query'),
                "evaluation_tags": {},
                "timestamp": datetime.now().isoformat()
            }
            comment_event = {
                "event_type": "COMMENT_POSTED",
                "payload": comment
            }
            self._process_next_event(comment_event)
            if not self.state['is_running']: break
            print(f"✅ {agent_id} topic proposal saved: {content[:40]}...")
            proposals.append(comment)
            time.sleep(0.1)
        self.state['proposals'] = proposals

    def _run_topic_selection_phase(self):
        print("\n[Topic Selection Phase] Agents select a topic to debate.")
        agents = self.state['agents']
        proposals = self.state['proposals']
        proposal_summaries = [f"{i+1}. {c['author_id']}: {c['content'][:30]}..." for i, c in enumerate(proposals)]
        vote_counts = [0] * len(proposals)
        for agent_id, agent in agents.items():
            prompt = "Select the topic to debate from the proposals below by number.\n" + "\n".join(proposal_summaries) + "\nRespond with a number only."
            response = agent.invoke(prompt, search_tool=self.state['search_tool'])
            try:
                choice = int(response.get('content', '1').strip())
                if 1 <= choice <= len(proposals):
                    vote_counts[choice-1] += 1
                    print(f"✅ {agent_id} selected: {choice}")
                else:
                    vote_counts[0] += 1
                    print(f"⚠️ {agent_id} invalid input, defaulting to 1")
            except Exception:
                vote_counts[0] += 1
                print(f"⚠️ {agent_id} number parsing failed, defaulting to 1")
        max_votes = max(vote_counts)
        winner_indices = [i for i, v in enumerate(vote_counts) if v == max_votes]
        selected_index = winner_indices[0]
        selected_topic = proposals[selected_index]
        self.state['selected_topic'] = selected_topic
        print(f"🎯 Selected topic: {selected_topic['author_id']} - {selected_topic['content'][:40]}...")

    def _run_focused_discussion_phase(self):
        print("\n[Focused Discussion Phase] Agents write replies on the selected topic.")
        agents = self.state['agents']
        db_manager = self.state['db_manager']
        thread_id = self.state['thread_id']
        selected_topic = self.state['selected_topic']
        topic_id = selected_topic['comment_id']
        replies = []
        for agent_id, agent in agents.items():
            if agent_id == selected_topic['author_id']:
                continue
            history = [f"{selected_topic['author_id']}: {selected_topic['content']}"]
            for reply in replies:
                history.append(f"{reply['author_id']}: {reply['content']}")
            prompt = (
                f"Debate topic: {self.topic}\n"
                f"Selected topic: {selected_topic['content']}\n"
                f"Previous discussion:\n" + "\n".join(history) + "\n\n"
                f"Write a reply based on the above discussion.\n\n"
                f"**Reply Types (consider various reactions)**:\n"
                f"1. **Agree and Supplement**: Agree with the opponent's opinion while providing additional information or perspective\n"
                f"2. **Partial Agreement**: Agree with some parts but present other perspectives\n"
                f"3. **Opposing Opinion**: Oppose the opponent's opinion with evidence\n"
                f"4. **Questions and Doubts**: Raise questions or doubts about the opponent's opinion\n"
                f"5. **Additional Information**: Provide new information or data based on the opponent's opinion\n"
                f"6. **Different Perspective**: Analyze from a different perspective than the opponent\n"
                f"7. **Topic Shift**: Shift the direction of the discussion to a new issue or perspective\n\n"
                f"**Reply Writing Principles**:\n"
                f"- Accurately understand and quote the opponent's opinion\n"
                f"- Present concrete evidence or data\n"
                f"- Maintain an independent perspective as an expert\n"
                f"- Add new value rather than simple agreement\n"
                f"- Consider shifting to a new topic if the discussion is at a standstill\n\n"
                f"Respond in JSON format."
            )
            response = agent.invoke(prompt, search_tool=self.state['search_tool'])
            content = response.get('content', '')
            action_tag = response.get('action', '[REPLY]')
            search_used = response.get('search_used', False)
            search_query = response.get('search_query')
            
            if search_used and search_query:
                content = f"[🔍 Search: {search_query}] {content}"
            
            comment_id = f"c_{int(time.time() * 1000)}_{agent_id}"
            reply = {
                "comment_id": comment_id,
                "thread_id": thread_id,
                "parent_id": topic_id,
                "author_id": agent_id,
                "content": content,
                "action_tag": action_tag,
                "search_used": response.get('search_used', False),
                "search_query": response.get('search_query'),
                "evaluation_tags": {},
                "timestamp": datetime.now().isoformat()
            }
            reply_event = {
                "event_type": "COMMENT_POSTED",
                "payload": reply
            }
            self._process_next_event(reply_event)
            if not self.state['is_running']: break
            print(f"✅ {agent_id} reply saved: {content[:40]}...")
            replies.append(reply)
            time.sleep(0.1)
        self.state['focused_replies'] = replies

    def _run_moderation_phase(self):
        print("\n[Moderation Phase] Analyze the debate situation with LLM after three agents cycle.")
        orchestrator = self.orchestrator
        db_manager = self.state['db_manager']
        thread_id = self.state['thread_id']
        
        all_comments = db_manager.get_full_thread_by_id(thread_id)
        recent_comments = all_comments[-10:]
        
        round_should_end = self._check_round_end_conditions(recent_comments)
        
        if round_should_end:
            print("🔄 Round end condition met: Starting new round")
            return True
        
        if not self._check_three_agents_cycle(recent_comments):
            print("⭕ Three agents cycle not complete: Continuing debate")
            self._continue_discussion()
            return False
        
        moderation_decision = self._llm_moderation_analysis(recent_comments)
        
        if moderation_decision['needs_intervention']:
            print(f"⚡ Intervention needed: {moderation_decision['reason']}")
            intervention_type = moderation_decision.get('intervention_type', 'general')
            
            if intervention_type == 'topic_change':
                print("🔄 Topic change: Starting new round")
                self._execute_topic_change_intervention(moderation_decision, recent_comments)
                return True
            else:
                self._execute_moderation_intervention(moderation_decision, recent_comments)
                return False
        else:
            print("⭕ No intervention needed: Continuing debate")
            self._continue_discussion()
            return False

    def _check_round_end_conditions(self, recent_comments):
        if len(recent_comments) < 3:
            return False
            
        last_3_comments = recent_comments[-3:]
        
        topic_change_keywords = ['new topic', 'topic shift', 'another perspective', 'new issue', 'topic change']
        for comment in last_3_comments:
            content = comment.get('content', '').lower()
            if any(keyword in content for keyword in topic_change_keywords):
                print(f"🔄 Topic change request detected: {comment['author_id']}")
                return True
        
        agent_comments = [c for c in last_3_comments if c['author_id'] in ['Analyst', 'Strategist', 'Quant']]
        if len(agent_comments) == 0:
            print("🔄 All agents no action: Round end")
            return True
        
        if len(agent_comments) >= 2:
            contents = [c['content'][:50] for c in agent_comments]
            if len(set(contents)) == 1:
                print("🔄 Agents' opinions deadlock: Round end")
                return True
        
        return False

    def _analyze_comment_trees(self, all_comments):
        trees = []
        current_tree = []
        
        for comment in all_comments:
            if comment.get('parent_id') is None:
                if current_tree:
                    trees.append(current_tree)
                current_tree = [comment]
            else:
                current_tree.append(comment)
        
        if current_tree:
            trees.append(current_tree)
        
        return trees

    def _analyze_tree_moderation_factors(self, tree):
        factors = {
            'confusion': 0,
            'conflict': 0,
            'deadlock': 0,
            'missing_view': 0,
            'lack_quantitative': 0
        }
        
        tree_content = " ".join([c.get('content', '') for c in tree]).lower()
        
        if any(word in tree_content for word in ['unclear', 'ambiguous', 'vague', 'confusion', 'complex']):
            factors['confusion'] += 1
            
        if any(word in tree_content for word in ['opposition', 'rebuttal', 'disagree', 'wrong', 'mistake']):
            factors['conflict'] += 1
            
        if tree_content.count('but') > 2 or tree_content.count('however') > 2:
            factors['deadlock'] += 1
            
        if len(tree_content.split()) < 100:
            factors['missing_view'] += 1
            
        if not any(word in tree_content for word in ['%', 'percent', 'figure', 'data', 'analysis', 'statistics']):
            factors['lack_quantitative'] += 1
        
        return factors

    def _continue_discussion(self):
        print("\n[Continue Discussion] No intervention needed, continuing replies.")
        agents = self.state['agents']
        db_manager = self.state['db_manager']
        thread_id = self.state['thread_id']
        
        recent_comments = db_manager.get_full_thread_by_id(thread_id)
        if len(recent_comments) < 2:
            return
            
        target_comment = recent_comments[-1]
        history = [f"{c['author_id']}: {c['content'][:100]}..." for c in recent_comments[-5:]]
        
        target_author = target_comment['author_id']
        available_agents = [aid for aid in agents.keys() if aid != target_author]
        
        if not available_agents:
            return
            
        agents_order = ['Analyst', 'Strategist', 'Quant']
        last_author = target_comment['author_id']
        
        if last_author in agents_order:
            current_index = agents_order.index(last_author)
            next_index = (current_index + 1) % 3
            next_agent = agents_order[next_index]
            
            if next_agent in available_agents:
                agent_id = next_agent
            else:
                agent_id = available_agents[0]
        else:
            agent_id = available_agents[0]
        
        print(f"🔄 Simple rotation logic:")
        print(f"   Last comment author: {last_author}")
        print(f"   Next agent: {next_agent if last_author in agents_order else 'N/A'}")
        print(f"   Available agents: {available_agents}")
        print(f"   Selected agent: {agent_id}")
        agent = agents[agent_id]
        
        prompt = (
            f"Debate topic: {self.topic}\n"
            f"Target comment: {target_comment['content']}\n"
            f"Previous discussion:\n" + "\n".join(history) + "\n\n"
            f"Write a reply to the above comment.\n\n"
            f"**Reply Types (consider various reactions)**:\n"
            f"1. **Agree and Supplement**: Agree with the opponent's opinion while providing additional information or perspective\n"
            f"2. **Partial Agreement**: Agree with some parts but present other perspectives\n"
            f"3. **Opposing Opinion**: Oppose the opponent's opinion with evidence\n"
            f"4. **Questions and Doubts**: Raise questions or doubts about the opponent's opinion\n"
            f"5. **Additional Information**: Provide new information or data based on the opponent's opinion\n"
            f"6. **Different Perspective**: Analyze from a different perspective than the opponent\n"
            f"7. **Topic Shift**: Shift the direction of the discussion to a new issue or perspective\n\n"
            f"**Reply Writing Principles**:\n"
            f"- Accurately understand and quote the opponent's opinion\n"
            f"- Present concrete evidence or data\n"
            f"- Maintain an independent perspective as an expert\n"
            f"- Add new value rather than simple agreement\n"
            f"- Consider shifting to a new topic if the discussion is at a standstill\n\n"
            f"Respond in JSON format."
        )
        
        response = agent.invoke(prompt, search_tool=self.state['search_tool'])
        content = response.get('content', '')
        action_tag = response.get('action', '[REPLY]')
        search_used = response.get('search_used', False)
        search_query = response.get('search_query')
        
        if search_used and search_query:
            content = f"[🔍 Search: {search_query}] {content}"
        
        comment_id = f"c_{int(time.time() * 1000)}_{agent_id}"
        
        comment = {
            "comment_id": comment_id,
            "thread_id": thread_id,
            "parent_id": target_comment['comment_id'],
            "author_id": agent_id,
            "content": content,
            "action_tag": action_tag,
            "search_used": response.get('search_used', False),
            "search_query": response.get('search_query'),
            "evaluation_tags": {},
            "timestamp": datetime.now().isoformat()
        }
        
        comment_event = {
            "event_type": "COMMENT_POSTED",
            "payload": comment
        }
        self._process_next_event(comment_event)
        print(f"✅ {agent_id} reply continued: {content[:40]}...")

    def _run_new_topic_phase(self):
        print("\n[New Topic Proposal Phase] Each agent proposes a new claim.")
        agents = self.state['agents']
        db_manager = self.state['db_manager']
        thread_id = self.state['thread_id']
        
        previous_comments = db_manager.get_full_thread_by_id(thread_id)
        discussion_summary = "\n".join([f"{c['author_id']}: {c['content'][:100]}..." for c in previous_comments[-5:]])
        
        proposals = []
        for agent_id, agent in agents.items():
            prompt = (
                f"Debate topic: {self.topic}\n"
                f"Previous discussion:\n{discussion_summary}\n\n"
                f"Based on the above discussion, propose a new claim.\n\n"
                f"**New Topic Proposal Types**:\n"
                f"1. **New Perspective**: A new perspective not covered in the existing discussion\n"
                f"2. **In-depth Analysis**: A new issue analyzed more deeply than the existing topic\n"
                f"3. **Expanded Topic**: A new area expanding the existing discussion\n"
                f"4. **Alternative Proposal**: An alternative perspective different from existing opinions\n"
                f"5. **Practical Application**: Connect theoretical discussion to actual investment strategy\n\n"
                f"**Proposal Principles**:\n"
                f"- Refer to existing discussion content but add new value\n"
                f"- Present specific and practical claims\n"
                f"- Include points that other agents can react to\n\n"
                f"Respond in JSON format."
            )
            response = agent.invoke(prompt, search_tool=self.state['search_tool'])
            content = response.get('content', '')
            action_tag = response.get('action', '[NEW CLAIM]')
            comment_id = f"c_{int(time.time() * 1000)}_{agent_id}"
            comment = {
                "comment_id": comment_id,
                "thread_id": thread_id,
                "parent_id": None,
                "author_id": agent_id,
                "content": content,
                "action_tag": action_tag,
                "search_used": response.get('search_used', False),
                "search_query": response.get('search_query'),
                "evaluation_tags": {},
                "timestamp": datetime.now().isoformat()
            }
            comment_event = {
                "event_type": "COMMENT_POSTED",
                "payload": comment
            }
            self._process_next_event(comment_event)
            if not self.state['is_running']: break
            print(f"✅ {agent_id} new topic proposal saved: {content[:40]}...")
            proposals.append(comment)
            time.sleep(0.1)
        self.state['proposals'] = proposals

    def _check_three_agents_cycle(self, recent_comments):
        if len(recent_comments) < 3:
            return False
        
        recent_authors = [c['author_id'] for c in recent_comments[-3:]]
        
        return len(set(recent_authors)) == 3 and len(recent_authors) == 3
    
    def _llm_moderation_analysis(self, recent_comments):
        orchestrator = self.orchestrator
        
        recent_content = "\n".join([
            f"{c['author_id']}: {c['content'][:200]}..." 
            for c in recent_comments[-5:]
        ])
        
        prompt = f"""
Analyze the recent debate situation and determine the need for intervention.

**Recent Debate Content:**
{recent_content}

**Intervention Criteria (more lenient):**
1. **Severe Lack of Evidence**: Only when there is no concrete data or evidence at all
2. **Clear Repetitive Loop**: Only when the same words are truly repeated
3. **Deadlock**: Only when there is no progress and only rebuttals
4. **Search Needed**: Only when there is no concrete latest information or data at all
5. **Topic Change**: Only when a new issue or perspective is clearly needed

**Intervention Types:**
- search_required: Only when there is no concrete data at all
- endless_loop: Only when repetitive discussion continues clearly
- topic_change: Only when a new topic shift is clearly needed
- evidence_needed: Only when evidence supplementation is clearly needed

**Important**: 
- Do not intervene if agents are already using search
- Set "needs_intervention": false if intervention is unnecessary
- Do not react too sensitively, intervene only when truly necessary

**Respond with the decision in JSON format:**
{{
    "needs_intervention": true/false,
    "reason": "Reason for intervention",
    "intervention_type": "search_required/endless_loop/topic_change/evidence_needed",
    "target_comment_id": "Recent comment ID (reply target)",
    "search_query": "Search keywords (e.g., 'Apple stock price 2024', 'Apple financial results Q3 2024', 'Apple revenue growth')"
}}
"""
        
        response = orchestrator.invoke(prompt)
        
        try:
            if isinstance(response, dict):
                decision = response
            else:
                import re
                import json
                json_match = re.search(r'{.*}', str(response), re.DOTALL)
                if json_match:
                    try:
                        decision = json.loads(json_match.group())
                    except json.JSONDecodeError as json_error:
                        print(f"❌ JSON parsing error: {json_error}")
                        print(f"JSON string: {json_match.group()}")
                        decision = {
                            "needs_intervention": False,
                            "reason": "JSON parsing error",
                            "intervention_type": "continue"
                        }
                else:
                    print(f"❌ JSON extraction failed: {response}")
                    decision = {
                        "needs_intervention": False,
                        "reason": "JSON extraction failed",
                        "intervention_type": "continue"
                    }
        except Exception as e:
            print(f"❌ Moderation decision parsing error: {e}")
            print(f"Response content: {response}")
            decision = {
                "needs_intervention": False,
                "reason": "Parsing error",
                "intervention_type": "continue"
            }
        
        return decision
    
    def _execute_moderation_intervention(self, decision, recent_comments):
        orchestrator = self.orchestrator
        db_manager = self.state['db_manager']
        thread_id = self.state['thread_id']
        
        intervention_type = decision.get('intervention_type', 'continue')
        
        if intervention_type == 'search_required':
            prompt = f"""
There is a lack of concrete data in the debate.
Guide agents on how to use the search function.

**Search Function Usage:**
- Searches are automatically conducted through Function Calling when needed
- Write responses including concrete data and statistics based on search results
- Use search when you need the latest stock prices, performance, news, etc.

**Role of the Orchestrator:** Guide agents to find and respond with the latest information through search.

Respond in JSON format:
{{
    "content": "Guide on search function usage and request search-based responses from agents",
    "intervention_type": "search_guidance"
}}
"""
            response = orchestrator.invoke(prompt)
            content = response.get('content', '')
            action_tag = '[INTERVENTION:SEARCH_BASED_RESPONSE]'
                
        elif intervention_type == 'endless_loop':
            prompt = f"""
The debate seems to be in a repetitive loop. Concisely present a new perspective.

**Debate Topic**: {self.topic}
**Recent Debate**: {recent_comments[-1]['content'][:100]}...

Concisely and clearly present a new perspective.
Respond in JSON format.
"""
            response = orchestrator.invoke(prompt)
            content = response.get('content', '')
            action_tag = '[INTERVENTION:NEW_PERSPECTIVE]'
            
        elif intervention_type == 'new_round':
            prompt = f"""
The current debate is at a deadlock. We will start a new round.

**Debate Topic**: {self.topic}
**Present a New Issue**: Present a new perspective or issue based on the existing discussion.

Respond in JSON format.
"""
            response = orchestrator.invoke(prompt)
            content = response.get('content', '')
            action_tag = '[INTERVENTION:NEW_ROUND]'
            
        else:
            prompt = f"""
Concise moderation of the debate situation.

**Debate Topic**: {self.topic}
**Reason for Moderation**: {decision.get('reason', '')}

Provide a concise and clear moderation response.
Respond in JSON format.
"""
            response = orchestrator.invoke(prompt)
            
            content = ''
            action_tag = '[INTERVENTION]'
            
            if isinstance(response, dict):
                if 'content' in response:
                    content = response.get('content', '')
                elif 'mediation' in response:
                    mediation = response.get('mediation', {})
                    issues = mediation.get('issues', [])
                    if issues:
                        content = f"Intervention: {issues[0].get('issue', '')}\nSuggestion: {issues[0].get('suggestion', '')}"
                elif 'reportTitle' in response:
                    content = f"Intervention Report: {response.get('reportTitle', '')}\n{response.get('introduction', {}).get('background', '')}"
                else:
                    content = str(response)
            else:
                content = str(response)
            
            if not content.strip():
                print("⭕ Empty moderation content")
                print(f"Response content: {response}")
                content = "Intervention: Additional information needed based on analysis of the debate situation."
        
        comment_id = f"orc_{int(time.time() * 1000)}_moderation"
        target_comment_id = decision.get('target_comment_id')
        
        if not target_comment_id and recent_comments:
            target_comment_id = recent_comments[-1]['comment_id']
        
        if intervention_type == 'topic_change':
            parent_id = None
        else:
            parent_id = target_comment_id
        
        moderation_comment = {
            "comment_id": comment_id,
            "thread_id": thread_id,
            "parent_id": parent_id,
            "author_id": 'Orchestrator',
            "content": content,
            "action_tag": action_tag,
            "search_used": response.get('search_used', False),
            "search_query": response.get('search_query'),
            "evaluation_tags": {},
            "timestamp": datetime.now().isoformat()
        }
        
        moderation_event = {
            "event_type": "COMMENT_POSTED",
            "payload": moderation_comment
        }
        self._process_next_event(moderation_event)
        print(f"⚡ Moderation intervention complete: {action_tag}")

    def _execute_topic_change_intervention(self, decision, recent_comments):
        orchestrator = self.orchestrator
        db_manager = self.state['db_manager']
        thread_id = self.state['thread_id']
        
        recent_content = "\n".join([
            f"{c['author_id']}: {c['content'][:100]}..." 
            for c in recent_comments[-5:]
        ])
        
        prompt = f"""
The current debate is at a deadlock or a new perspective is needed. We will shift the topic and start a new round.

**Current Debate Summary**:
{recent_content}

**Present a New Perspective**: Present a new issue from a different perspective than the existing discussion.
Concisely and clearly present a new topic.

Respond in JSON format:
{{
    "content": "New perspective and issue",
    "topic_change_reason": "Reason for topic change"
}}
"""
        
        response = orchestrator.invoke(prompt)
        
        content = ''
        if isinstance(response, dict):
            if 'content' in response:
                content = response.get('content', '')
            elif 'intervention_content' in response:
                content = response.get('intervention_content', '')
            else:
                content = str(response)
        else:
            content = str(response)
        
        if not content.strip():
            content = "Restarting the debate from a new perspective."
        
        comment_id = f"orc_{int(time.time() * 1000)}_topic_change"
        
        topic_change_comment = {
            "comment_id": comment_id,
            "thread_id": thread_id,
            "parent_id": None,
            "author_id": 'Orchestrator',
            "content": f"[Topic Change] {content}",
            "action_tag": '[INTERVENTION:TOPIC_CHANGE]',
            "timestamp": datetime.now().isoformat()
        }
        
        topic_change_event = {
            "event_type": "COMMENT_POSTED",
            "payload": topic_change_comment
        }
        
        self._process_next_event(topic_change_event)
        print(f"🔄 Topic change intervention complete: {content[:50]}...")
        
        return True

    def _check_moderation_needed(self):
        from config import MODERATION_CONFIG
        
        if not MODERATION_CONFIG['enable_dynamic_moderation']:
            return
        
        recent_comments = self.state['db_manager'].get_recent_comments_by_thread(
            self.state['thread_id'], 
            limit=10
        )
        
        if len(recent_comments) < 2:
            return
        
        intervention_signals = self.orchestrator.analyze_intervention_timing(
            recent_comments, 
            self.state['thread_id']
        )
        
        if (intervention_signals['immediate'] > 0 or 
            intervention_signals['quick'] > 0 or 
            intervention_signals['regular'] > 0):
            intervention_response = self.orchestrator.generate_intervention_response(
                intervention_signals, 
                recent_comments
            )
            
            if intervention_response['type']:
                intervention_event = {
                    "event_type": "ORCHESTRATOR_INTERVENTION",
                    "payload": intervention_response,
                    "thread_id": self.state['thread_id'],
                    "timestamp": datetime.now().isoformat()
                }
                
                self._process_next_event(intervention_event)
                print(f"🎯 Intervention event created: {intervention_response['type']}")
    
    def _process_next_event(self, event: dict):
        event_type = event['event_type']
        
        if event_type == 'COMMENT_POSTED':
            self.state['db_manager'].save_comment(event['payload'])
            self.state['turn_count'] += 1
            self.state['consecutive_no_actions'] = 0
            print(f"✅ Comment saved: {event['payload']['author_id']} - {event['payload']['action_tag']}")
            
            if self._should_end_debate():
                self._end_debate()
            
        elif event_type == 'NO_ACTION_TAKEN':
            self.state['consecutive_no_actions'] += 1
            print(f"😴 NO_ACTION: {event['agent_id']} ({self.state['consecutive_no_actions']}/{self.config['consecutive_no_action_limit']})")
            
        elif event_type == 'EVALUATION_SAVED':
            self.state['db_manager'].update_evaluation_tag(
                event['comment_id'],
                event['evaluator_id'],
                event['evaluation_tag']
            )
            print(f"📊 Evaluation saved: {event['evaluator_id']} → {event['evaluation_tag']}")
            
        pass
    
    def _should_end_debate(self) -> bool:
        if self.state['consecutive_no_actions'] >= self.config['consecutive_no_action_limit']:
            print("🏁 End condition 1: Activity lull")
            return True
        
        stats = self.state['db_manager'].get_debate_statistics(self.state['thread_id'])
        print(f"📊 Current comment count: {stats['total_comments']}/{self.config['max_comments']}")
        if stats['total_comments'] >= self.config['max_comments']:
            print("🏁 End condition 2: Max comment count reached")
            return True
        
        if time.time() - self.state['last_activity_time'] > self.config['max_time_seconds']:
            print("🏁 End condition 3: Time limit")
            return True
        
        return False
    
    def _end_debate(self):
        print("🏁 Debate ended")
        
        debate_data = self._collect_debate_data()
        final_report = self.orchestrator.generate_final_report(debate_data)
        
        self._save_final_results(final_report)
        
        self.state['is_running'] = False
    
    def _collect_debate_data(self) -> dict:
        comments = self.state['db_manager'].get_full_thread_by_id(self.state['thread_id'])
        statistics = self.state['db_manager'].get_debate_statistics(self.state['thread_id'])
        
        evaluations = {}
        for comment in comments:
            if 'evaluation_tags' in comment and comment['evaluation_tags']:
                evaluations[comment['comment_id']] = comment['evaluation_tags']
        
        return {
            "topic": self.topic,
            "thread_id": self.state['thread_id'],
            "comments": comments,
            "evaluations": evaluations,
            "statistics": statistics,
            "start_time": self.state.get('start_time', time.time()),
            "end_time": time.time()
        }
    
    def _save_final_results(self, final_report: str):
        save_to_csv("output.csv", self.topic, "true", [], final_report)
        
        with open("final_report.txt", "w", encoding="utf-8") as f:
            f.write(f"Debate topic: {self.topic}\n")
            f.write(f"Debate ID: {self.state['thread_id']}\n")
            f.write(f"Creation time: {datetime.now().isoformat()}\n")
            f.write("=" * 50 + "\n\n")
            f.write(final_report)
        
        print("✅ Final results saved")
        print(f"📄 Report: final_report.txt")
        print(f"📊 Data: output.csv")

def save_to_csv(filename, user_query, safety, turns, final_report):
    with open(filename, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["user_query", "safety", "turns", "final_report"])
        writer.writerow([user_query, safety, turns, final_report]) 