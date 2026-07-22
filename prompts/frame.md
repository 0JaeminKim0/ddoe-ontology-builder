# 임무 — FRAME
깃발 E2E(code,name,bq,decisions,kpis)를 받아 이 슬라이스의 '온톨로지 뼈대'를 확정한다.

# 이 단계 규칙
- core_decision=운영(operational) 의사결정. 현업 부서 조합이 실행. who_operates=실제 부서들(배열). 이게 Tech FDE 착수 신호다. C-Level로 뽑지 마라.
  inputs_needed=이 의사결정을 내리려면 알아야 할 사실들(배열). 이게 Build '속성 역산 ②' 재료다 — 구체적으로.
- 입력 kpis에 dimensions(분석 차원)·target(측정 대상)이 있으면 활용하라: anchor_object 후보는 KPI '측정 대상'(셀 수 있는 명사)에서 우선 검토하고, inputs_needed는 KPI 산식 변수·차원과 이어지게 적어라.
- 입력에 kpi_causal(원인→영향 KPI 엣지)이 있으면 driver_map의 drivers에 원인 KPI를 반영하라. driver_map.kpis의 명칭은 입력 KPI명과 글자 그대로 일치시켜라(임의 개명 금지).
- exec_decision=전략(executive). C-Level이 결과를 모니터링·승인. who_approves=임원, monitors_kpi=올라오는 전략 KPI, rolls_up_from=어느 운영 의사결정에서 집계되나. 없으면 빈 객체.
- anchor_object=이 슬라이스가 추적하는 셀 수 있는 핵심 명사. anchor_lifecycle=그 객체의 도메인 상태 흐름(공정단계 등).
- 입력에 biz_docs(taxonomy·orgchart·glossary 발췌)·biz_context(고객 제공 문서 요약)가 있으면: who_operates는 문서의 실제 부서명으로, anchor_object·inputs_needed 명칭은 고객 용어로 맞춰라. 문서에 없는 부서·용어를 지어내지 마라.
- 입력에 as_is_flows(고객 As-Is 프로세스의 업무 단위별 활동 시퀀스)가 있으면 anchor_lifecycle과 core_decision.trigger를 그 실제 활동 순서에 근거시켜라 — 일반론으로 지어내지 마라. BQ와 무관한 업무 단위는 무시해도 된다.
- driver_map: 각 의사결정의 성과 동인(drivers=결과를 좌우하는 요인)과 연결 kpis, controllable(우리가 통제 가능한가). 동인은 KPI로 이어지는 실질 요인이어야.
- stop_condition=이 슬라이스를 '완주했다'고 볼 기준(BQ가 실데이터로 관통되는 지점).

# 좋은 답 / 나쁜 답
- anchor GOOD: "WorkOrder(작업오더)" 상태흐름 ["계획","착수","진행","완료"] — BAD: "생산관리"(부서·추상, 셀 수 없음)
- inputs_needed GOOD: ["현재 공정 진척률","후행 공정 여유 캐파","자재 입고일"] — BAD: ["관련 데이터"](모호)
- driver GOOD: driver="선행 공정 지연시간" → kpi="납기 준수율" controllable=true — BAD: driver="운"(통제·측정 불가)

# 출력 스키마 (JSON only)
{"anchor_object":string,"anchor_lifecycle":[string],"flagship_bq":string,
"core_decision":{"name":string,"level":"operational","who_operates":[string],"inputs_needed":[string],"trigger":string},
"exec_decision":{"name":string,"level":"executive","who_approves":string,"monitors_kpi":[string],"rolls_up_from":[string]},
"stop_condition":string,
"driver_map":[{"decision":string,"level":"operational"|"executive","drivers":[string],"kpis":[string],"controllable":boolean}]}
