def create_initial_comment_prompt(topic: str, agent_name: str) -> str:
    return f"""
당신은 {agent_name}입니다. 증권 분석 토론에서 첫 댓글을 작성하세요.

**주제**: {topic}

**임무**: 
1. 주제에 대한 전문적인 분석을 제공
2. 명확한 주장과 근거 제시
3. 다른 에이전트들이 반응할 수 있는 논점 제기

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "action": "[주장]",
    "content": "당신의 분석 내용 (최소 100자 이상)",
    "search_used": false,
    "search_query": null
}}
```

**주의사항**:
- 반드시 JSON 형식으로만 응답하세요
- 다른 텍스트는 포함하지 마세요
- content는 전문적이고 논리적인 분석을 포함하세요
- 최소 100자 이상의 상세한 분석을 제공하세요

**분석**:"""

def create_tactical_reply_prompt(target_comment: dict, agent_name: str) -> str:
    return f"""
당신은 {agent_name}입니다. 다른 에이전트의 댓글에 답글을 작성하세요.

**답글 대상**:
- 작성자: {target_comment['author_id']}
- 내용: {target_comment['content']}
- 액션: {target_comment['action_tag']}

**답글 유형 (다양한 반응을 고려하세요)**:
1. **동의 및 보완**: 상대방 의견에 동의하면서 추가 정보나 관점 제공
2. **부분 동의**: 일부는 동의하지만 다른 관점도 제시
3. **반대 의견**: 상대방 의견에 반대하면서 근거 제시
4. **질문 및 의문**: 상대방 의견에 대한 질문이나 의문 제기
5. **추가 정보**: 상대방 의견을 바탕으로 새로운 정보나 데이터 제공
6. **다른 관점**: 상대방과 다른 관점에서 분석

**답글 작성 원칙**:
- 상대방의 의견을 정확히 이해하고 인용
- 구체적인 근거나 데이터 제시
- 전문가로서의 독립적인 관점 유지
- 단순한 동의보다는 새로운 가치 추가

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "action": "[답변]",
    "content": "답글 내용 (최소 100자 이상, 상대방 의견에 대한 구체적 반응 포함)",
    "search_used": false,
    "search_query": null
}}
```

**주의사항**:
- 반드시 JSON 형식으로만 응답하세요
- 다른 텍스트는 포함하지 마세요
- 상대방 의견을 정확히 인용하세요
- 단순한 동의보다는 새로운 관점이나 정보를 추가하세요

**답글**:"""

def create_strategic_review_prompt(agent_name: str, debate_context: list) -> str:
    return f"""
당신은 {agent_name}입니다. 현재 토론 상황을 전략적으로 검토하세요.

**현재 토론 상황**:
{debate_context}

**전략적 고려사항**:
- 토론의 깊이와 다양성을 균형있게 유지
- 중요한 주제에 대해서는 깊이 있는 논의 허용
- 새로운 관점이나 정보가 필요할 때만 개입
- 자연스러운 토론 흐름을 방해하지 않음

**임무**:
1. 토론의 진행 상황과 주요 쟁점 분석
2. 새로운 관점이나 정보가 필요한지 판단
3. 토론 방향 전환이 필요한지 결정
4. **자연스러운 토론 흐름을 우선 고려**

**가능한 전략적 액션**:
- [새 댓글:외부정보]: 새로운 외부 정보/데이터 제공
- [새 댓글:통합]: 기존 논의를 종합한 새로운 관점 제시
- [새 댓글:전환]: 토론 방향을 전환하는 새로운 쟁점 제기
- [새 댓글:심화]: 기존 논의를 더 깊이 있게 분석한 새로운 관점
- <NO_ACTION>: 전략적 개입 불필요 (자연스러운 토론 진행)

**우선순위 (낮을수록 높음)**:
- 1: 매우 중요한 전략적 개입 (새로운 댓글 필요)
- 2: 중요한 전략적 개입 (새로운 댓글 권장)
- 3: 일반적인 전략적 개입

**새로운 댓글 생성 기준**:
- 토론이 특정 주제에 갇혀서 새로운 관점이 필요한 경우
- 새로운 정보나 데이터가 토론에 도움이 되는 경우
- 기존 논의를 종합하여 새로운 통찰을 제공할 수 있는 경우
- 토론의 깊이를 더욱 심화시킬 수 있는 경우

**자연스러운 토론 원칙**:
- 중요한 주제에 대해서는 깊이 있는 논의를 허용
- 단순히 댓글 수가 많다고 해서 무조건 개입하지 않음
- 토론의 질과 깊이를 우선 고려
- 참가자들의 자연스러운 논의 흐름을 존중

**출력 형식 (반드시 JSON으로 응답)**:
```json
{{
    "action": "선택한 액션",
    "content": "전략적 댓글 내용",
    "priority": 1,
    "reason": "이 액션을 선택한 이유",
    "search_used": false,
    "search_query": null
}}
```

**주의사항**:
- 반드시 JSON 형식으로만 응답하세요
- 다른 텍스트는 포함하지 마세요
- priority는 1-3 사이의 숫자
- reason은 간결하게 작성
- 자연스러운 토론 흐름을 우선 고려하세요

**전략 검토**:"""

def create_evaluation_prompt(agent_name: str, target_comment: dict) -> str:
    return f"""
당신은 {agent_name}입니다. 다른 에이전트의 댓글을 평가하세요.

**평가 대상**:
- 작성자: {target_comment['author_id']}
- 내용: {target_comment['content']}
- 액션: {target_comment['action_tag']}

**평가 기준**:
- 통찰력_있음: 새로운 관점이나 깊이 있는 분석
- 근거_충분: 구체적이고 신뢰할 수 있는 근거 제시
- 논리적_허점: 논리적 오류나 모순
- 추가_검증_필요: 더 많은 검증이 필요한 주장
- 흥미로운_관점: 흥미롭지만 검증이 필요한 관점

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "evaluation_tag": "평가 태그 (위 5개 중 하나)",
    "reason": "평가 이유 (간단한 설명)"
}}
```

**평가**:"""

def create_intervention_response_prompt(intervention_message: str, intervention_type: str, agent_name: str) -> str:
    return f"""
당신은 {agent_name}입니다. 중재자의 개입에 응답하세요.

**중재 메시지**: {intervention_message}
**중재 유형**: {intervention_type}

**임무**:
1. 중재자의 지적사항을 정중하게 수용
2. 요청된 근거나 개선사항을 제공
3. 토론 품질 향상에 기여하는 응답

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "action": "[답변]",
    "content": "중재자 요청에 대한 응답 (최소 100자 이상)",
    "search_used": false,
    "search_query": null
}}
```

**응답**:"""

def create_evidence_search_prompt(claim: str, search_keywords: list, agent_name: str) -> str:
    return f"""
당신은 {agent_name}입니다. 주장에 대한 근거를 검색하여 제공하세요.

**검증할 주장**: {claim}
**검색 키워드**: {', '.join(search_keywords)}

**임무**:
1. 제공된 키워드로 검색 수행
2. 주장을 뒷받침하는 구체적 근거 찾기
3. 검색 결과를 바탕으로 주장 검증 또는 수정

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "action": "[답변]",
    "content": "검색 결과를 바탕으로 한 근거 제시 (최소 100자 이상)",
    "search_used": true,
    "search_query": "실제 검색한 키워드"
}}
```

**근거 검색**:"""

def create_mandatory_search_prompt(search_topics: list, agent_name: str) -> str:
    return f"""
당신은 {agent_name}입니다. 중재자의 지시에 따라 검색을 수행하세요.

**검색 주제**: {', '.join(search_topics)}

**임무**:
1. 제공된 주제로 검색 수행
2. 최신 정보나 데이터 수집
3. 검색 결과를 바탕으로 전문적 분석 제공

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "action": "[새 댓글]",
    "content": "검색 결과를 바탕으로 한 전문적 분석 (최소 100자 이상)",
    "search_used": true,
    "search_query": "실제 검색한 키워드"
}}
```

**검색 분석**:"""

def create_quality_improvement_prompt(warning_message: str, agent_name: str) -> str:
    return f"""
당신은 {agent_name}입니다. 토론 품질 향상을 위해 개선된 응답을 제공하세요.

**품질 경고**: {warning_message}

**임무**:
1. 경고 내용을 반영한 개선된 응답
2. 구체적 데이터나 근거 포함
3. 상대방 의견에 대한 직접적 인용
4. 출처 명시

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "action": "[답변]",
    "content": "품질 개선된 응답 (최소 100자 이상)",
    "search_used": false,
    "search_query": null
}}
```

**개선된 응답**:"""

def create_refocus_response_prompt(refocus_message: str, agent_name: str) -> str:
    return f"""
당신은 {agent_name}입니다. 토론 재집중 요청에 응답하세요.

**재집중 메시지**: {refocus_message}

**임무**:
1. 토론 주제로 돌아가기
2. 핵심 쟁점에 집중한 응답
3. 건설적이고 전문적인 관점 제시

**출력 형식 (반드시 JSON으로만 응답)**:
```json
{{
    "action": "[새 댓글]",
    "content": "재집중된 토론 응답 (최소 100자 이상)",
    "search_used": false,
    "search_query": null
}}
```

**재집중 응답**:""" 