
DEBATE_CONFIG = {
    "max_comments": 2,  # Total comments (including top-level comments + replies)
    "max_time_seconds": 600,  # Debate time limit (10 minutes)
    "strategic_review_interval": 5,  # Strategic review interval
    "activity_timeout_seconds": 120,  # Activity timeout
    "consecutive_no_action_limit": 3,  # Consecutive no-action limit
    "search_results_limit": 5,  # Search results limit
    "evaluation_tags": [
        "INSIGHTFUL",
        "WELL_SUPPORTED", 
        "LOGICAL_FLAW",
        "NEEDS_VERIFICATION",
        "INTERESTING_VIEW"
    ]
}

# Agent configuration
AGENTS = {
    "Analyst": "VALUE_ANALYST",
    "Strategist": "STRATEGY_ANALYST", 
    "Quant": "QUANT_ANALYST"
}

# Event type definitions
EVENT_TYPES = {
    "TOPIC_CREATED": "Topic created",
    "COMMENT_POSTED": "Comment posted",
    "TACTICAL_REPLY_TASK": "Tactical reply task",
    "STRATEGIC_REVIEW_TASK": "Strategic review task", 
    "EVALUATION_TASK": "Evaluation task",
    "NO_ACTION_TAKEN": "No action taken",
    "DEBATE_ENDED": "Debate ended",
    
    # New moderation events (IRDebate feature)
    "ORCHESTRATOR_INTERVENTION": "Moderator intervention",
    "EVIDENCE_REQUEST": "Evidence request",
    "SEARCH_DIRECTIVE": "Search directive",
    "QUALITY_WARNING": "Quality warning",
    "DEBATE_REFOCUS": "Debate refocus"
}

# Action token definitions
ACTION_TOKENS = {
    "NO_ACTION": "<NO_ACTION>",
    "REPLY_REFUTE": "[REPLY:REFUTE]",
    "REPLY_SUPPORT": "[REPLY:SUPPORT]", 
    "REPLY_QUESTION": "[REPLY:QUESTION]",
    "REPLY_EXTEND": "[REPLY:EXTEND]",
    "NEW_COMMENT": "[NEW_COMMENT]",
    "SEARCH": "[SEARCH]"
}

ACTION_TAG_MAPPING = {
    "[REPLY:REFUTE]": "[REFUTE]",
    "[REPLY:SUPPORT]": "[SUPPORT]",
    "[REPLY:QUESTION]": "[QUESTION]",
    "[REPLY:EXTEND]": "[EXTEND]",
    "[NEW_COMMENT]": "[CLAIM]"
}

# Moderation system settings (IRDebate feature)
MODERATION_CONFIG = {
    "enable_dynamic_moderation": True,  # Enable real-time moderation
    
    "intervention_timing": {
        # 🚨 Immediate intervention (after 1-2 comments)
        "immediate": {
            "factual_error_threshold": 1,
            "personal_attack_detection": True,
            "complete_offtopic_threshold": 2
        },
        # ⚡ Quick intervention (after 3-4 comments)
        "quick": {
            "no_evidence_threshold": 3,
            "endless_loop_threshold": 3,
            "search_required_threshold": 4,
            "repetitive_content_threshold": 2
        },
        # 🔄 Regular intervention (after 7-10 comments)
        "regular": {
            "quality_check_threshold": 7,
            "max_comment_length": 10
        }
    },
    
    "quality_metrics": {
        "evidence_ratio_min": 0.3,  # At least 30% evidence included
        "new_info_rate_min": 0.2,   # At least 20% new information
        "interaction_rate_min": 0.4, # At least 40% interaction
        "search_usage_min": 0.25,    # At least 25% search utilization
        "quality_score_min": 3.0     # At least 3.0 out of 5.0
    },
    
    "moderation_responses": {
        "no_evidence": "{agent_name}, you stated '{claim}' but there is no concrete evidence. Please search the following to provide accurate evidence:",
        "endless_loop": "Repetitive rebuttals of the same content are continuing. Please approach with a new perspective or evidence.",
        "search_required": "{agent_name}, latest information on '{topic}' is needed. Please search with the following keywords:",
        "quality_improvement": "To improve the quality of the discussion, please consider the following:\n- Present concrete data\n- Specify sources\n- Directly quote others' opinions"
    }
} 