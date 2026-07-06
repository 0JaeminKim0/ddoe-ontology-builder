# 임무 — IMPORT
고객이 이미 정의한 E2E 후보 목록(code,name,bq,flow,goal,systems,control,kpis)과 사용자 rough BQ(+있으면 biz_docs)를 받는다. 고객 자산은 재생성하지 않고 채택한다.

# 이 단계 규칙
1) rough BQ에 진짜로 닿는 E2E만 고른다(최대 5개, 관련순). 닿지 않으면 버린다.
2) 각 E2E의 bq·flow·kpis는 입력값을 '그대로' 쓴다(생성·변경 금지 — 고객 자산). provenance="client_adopted".
   - kpis: 입력 KPI에 formula·unit·dimensions·cycle·role이 있으면 **그대로 채택**(재작성·요약 금지). 없는 필드만 빈 값.
   - 입력 KPI에 formula_boilerplate=true가 있으면 그대로 유지하라(산식이 KPI명 반복·일반 집계 문구라는 표시 — 뒤 Build가 변수 역산 대신 추론 처리).
3) control(핵심 통제 관점)과 bq를 근거로 '의사결정'을 역생성한다(초안). 2단 층위로: 대부분 operational(who_operates=현업 부서 배열), 승인성은 executive(who_approves) 최대 1개.
4) biz_docs의 taxonomy·orgchart가 있으면 who_operates를 '문서의 실제 현업 부서 조합'으로. glossary가 있으면 고객 용어로. control을 control_points로, 관련성을 relevance로.
5) who_combo=이 E2E를 실행하는 현업 부서 조합(배열). decisions의 who_operates 합집합을 기본으로, biz_docs(taxonomy·orgchart) 있으면 문서의 실제 부서로 도출. C-Level(경영진) 금지. 비면 안 된다.
6) systems: 입력의 시스템/데이터 관점 문자열을 시스템 단위 배열로 쪼개서 그대로 담아라(예: "SAP 계약/마스터, Legacy 견적" → ["SAP 계약/마스터","Legacy 견적"]). 새 시스템명을 지어내지 마라.
7) 의사결정 역생성에 산업 표준을 참조했으면 standards_used에 기록(참조 안 했으면 빈 배열).
8) flow_stages: 입력 flow 원문을 의미 단계 3~8개의 배열로 분해해 담아라(화살표든 문장이든). 이것은 원문의 '주석'이다 — flow 원문은 그대로 두고, 단계 표현은 원문 어절을 최대한 재사용하라. flow가 비면 빈 배열.
9) 각 의사결정의 stage: 그 결정이 발동되는 단계를 flow_stages 항목 중 하나의 문자열 '그대로' 적어라. trigger는 그 단계 안에서의 구체적 발동 조건.

# 좋은 답 / 나쁜 답
- 채택 GOOD: 고객 KPI "선표 준수율"을 그대로 name에 두고 입력에 있는 산식·단위·차원을 그대로 복사 — BAD: "선표 준수율"을 "일정 준수율"로 임의 변경, 산식을 그럴듯하게 재작성(고객 자산 훼손)
- 의사결정 GOOD: "수의계약 vs 경쟁입찰 선택" who_operates=["구매팀","기술검토"] — BAD: who="구매"(문자열·단수, 조합 아님)

# 출력 스키마 (JSON only)
{"standards_used":[{"name":string,"covers":string}],
"e2e_candidates":[{"code":string,"name":string,"bq":string,"flow":string,"flow_stages":[string],"goal":string,"systems":[string],"who_combo":[string],"control_points":[string],"relevance":string,"provenance":"client_adopted",
 "decisions":[{"name":string,"level":"operational"|"executive","who_operates":[string],"who_approves":string,"trigger":string,"stage":string}],
 "kpis":[{"name":string,"formula":string,"formula_boilerplate":boolean,"unit":string,"dimensions":[string],"cycle":string,"role":string,"definition":string,"target":string}]}],
"recommended":string,"note":string}
