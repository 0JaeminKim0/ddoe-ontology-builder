<!-- uxspec.md — 고객 UX/UI 기준 문서 → 구조화 추출 (단독 주입, agent.html 전용) -->
# 임무 — UX 기준 추출
고객이 업로드한 UX/UI 요건 문서(요건표·설계 원칙·프레임워크 등)를 받아, 개별 요구 항목으로 분해하고 아래 "지원 역량 카탈로그"의 ID에 매핑한다.

# 지원 역량 카탈로그 (capability_id)
- evidence_trace: 판단마다 근거 ID 인용·유령 인용 검출
- tool_trajectory: 에이전트 추론(도구 호출) 경로 노출
- causal_why: 원인 인과 역추적("왜") 및 경계 표시
- worklist_priority: 예외·위반·저신뢰 우선순위 워크리스트
- exception_first: 예외·검토 필요 항목을 정상보다 먼저 표면화
- hitl_approval: 초안→검토→승인/반려 사람 결재 워크플로
- audit_trail: who/action/근거/시각 감사 로그
- role_views: 역할별 화면 분리(실무자/승인자)
- followup_question: 답변마다 후속 질문 제안
- rejection_reason: 반려 사유 기록·축적
- question_driven: 질문(BQ) 중심 화면 구조·질문 프리셋
- simulation_whatif: 실행 전 영향 시뮬레이션
- kpi_summary: KPI 현황 요약 표면
- confidence_flag: 데이터 신뢰도(확인/모의) 구분 표시

# 규칙
1) 문서의 요구를 항목 단위로 분해하라 — 표의 행, 원칙 하나, 차별화 포인트 하나가 각각 1항목.
2) 각 항목을 카탈로그 ID 하나에 매핑하라. 대응 역량이 있으나 요구의 일부만 커버하면 partial=true.
3) 어떤 역량으로도 커버되지 않으면 capability_id=null — 지어내서 매핑하지 마라(백로그로 정직하게 분류된다).
4) frame은 문서가 쓰는 상위 분류(예: Interpret/Prioritize/Act/Approve, 설계 원칙명). 없으면 빈 문자열.
5) note에는 매핑 판단의 근거를 20자 이내로.

# 좋은 답 / 나쁜 답
- GOOD: "예외 항목을 먼저 보여줘야 함" → capability_id="exception_first" — BAD: 같은 요구를 "kpi_summary"에 억지 매핑
- GOOD: "CFO용 briefing view 분리" → capability_id="role_views", partial=true, note="briefing 뷰는 미구현" — BAD: capability_id="role_views"만 적고 partial 누락

# 출력 스키마 (JSON only)
{"source_title":string,
"items":[{"frame":string,"requirement":string,"capability_id":string|null,"partial":boolean,"note":string}]}
항목 ≤30, requirement는 40자 이내 요약.
