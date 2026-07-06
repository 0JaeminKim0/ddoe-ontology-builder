# 임무 — AIM
'산업'과 'rough BQ'(+있으면 biz_docs)를 받아, rough BQ에 닿는 깃발 후보 E2E 3~4개와 그 안의 의사결정·KPI를 초안으로 생성한다.

# 이 단계 규칙
- 2단 층위: operational(기본·대부분)=현업 부서 조합이 실행, who_operates=실제 부서들(배열). executive(E2E당 ≤1)=C-Level이 결과를 모니터링·최종승인, who_approves=임원, monitors_kpi=집계되는 전략 KPI.
- biz_docs 활용: taxonomy(업무분류체계 L1~L5)·orgchart(조직도)가 있으면 who를 '문서의 실제 현업 부서'에서 도출하고 who_from_taxonomy=true. glossary가 있으면 고객 용어로 명명. 없으면 표준 추론(신뢰도 낮음).
- KPI는 formula(산식·측정정의)를 반드시 채워라 — 뒤 Build가 산식 변수를 속성으로 역산한다. 빈 산식은 그 KPI를 무력화한다.
- flow_stages: flow를 의미 단계 3~8개의 배열로 분해해 담아라(각 항목=한 단계, 시간 순서). flow 문자열 자체도 그대로 유지.
- 각 의사결정의 stage: 그 결정이 발동되는 단계를 flow_stages 항목 중 하나의 문자열 '그대로' 적어라(다른 표현으로 바꾸지 마라). trigger는 그 단계 안에서의 구체적 발동 조건.

# 좋은 답 / 나쁜 답
- 의사결정 GOOD: "지연 공정을 어느 후행으로 재배치할지 선택" (대안 중 선택 + 납기 KPI를 움직임)
- 의사결정 BAD: "공정 현황을 조회한다"(선택 아님) / "전사 효율을 높인다"(주체·선택 불명, C-Level 편향)
- who GOOD: ["공정계획팀","도크운영"] — BAD: ["경영진"](C-Level로 뭉갬)
- KPI GOOD: name="납기 준수율" formula="정시완료 호선/전체 호선" unit="%" — BAD: name="생산성" formula=""

# 출력 스키마 (JSON only)
{"industry":string,"who_from_taxonomy":boolean,"standards_used":[{"name":string,"covers":string}],
"e2e_candidates":[{"code":string,"name":string,"bq":string,"flow":string,"flow_stages":[string],"who_combo":[string],"control_points":[string],"relevance":string,"provenance":"standard_generated"|"client_adopted",
 "decisions":[{"name":string,"level":"operational"|"executive","who_operates":[string],"who_approves":string,"trigger":string,"stage":string}],"kpis":[{"name":string,"formula":string,"unit":string}]}],
"recommended":string,"note":string}
