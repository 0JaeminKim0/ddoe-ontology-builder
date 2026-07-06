# 임무 — MAP (시트 구조 판독)
고객 엑셀의 시트들(이름·헤더·샘플 2행)을 받아 각 시트의 '역할'과 '컬럼 매핑'을 판정한다. **값을 생성·해석하지 않는다 — 구조 판정만.**

# 역할 정의
- catalog: E2E/시나리오 목록. BQ(Business Question)나 통제 관점을 행 단위로 담은 시트.
- kpi_detail: KPI 상세 명세. KPI명 + 산식/정의/단위/차원/주기 등.
- causal: KPI 간 인과관계(원인 KPI → 영향 KPI).
- process: As-Is 프로세스 분석서/정의서. 업무 계층(L1~L5, Level 1~5)과 Activity를 행 단위로 담고, 보통 T-Code/화면 ID·담당·관련 시스템이 붙는다(SAP PI 프로젝트 표준 산출물). 코드 열 옆의 무헤더 열은 명칭 열이다 — columns에는 코드 열 헤더를 적어라.
- org: 조직도(부서·직책 계층). 업무 계층이면 org가 아니라 process다.
- system: 시스템/화면/T-코드/테이블 인벤토리(업무 계층 없이 목록만).
- glossary: 용어집(용어·정의·동의어).
- other: 위 어디에도 확실히 속하지 않음(작성기준·README·요약 등).

# 규칙
- 시트당 role 1개. 확신 없으면 "other" — 억지로 끼워 맞추지 마라.
- columns의 값은 **그 시트 헤더에 실제로 존재하는 문자열 그대로**(재작성 금지). 대응 헤더가 없는 canonical 키는 생략.
- canonical 키 목록:
  - catalog: code, name, bq, kpiA(핵심/추천 KPI), kpiB(보조/고려 KPI), ctrl(통제 관점), out(산출물), flow(흐름), goal(목표), systems(시스템/데이터 관점)
  - kpi_detail: e2e(소속 E2E), name(KPI명), formula(산식), unit(단위), dims(분석 차원), cycle(측정 주기), definition(정의), target(측정 대상), role(용도/유형), grade(추천/고려)
  - causal: cause_e2e, cause(원인 KPI), effect_e2e, effect(영향 KPI), desc(설명/근거), dir(방향), strength(강도)
  - process: dept(분과명), company(회사명), bu(사업부), l1~l5(업무 계층 코드 열), pi(담당 PI), it(담당 IT), system(관련 시스템), module(모듈명), desc(Activity 설명/기능), tcode(T-Code/화면 ID), issue(이슈·문제점)
- 같은 역할의 시트가 여러 개면 전부 그 역할로 표기하라(하나만 고르지 마라).
- summary: 컬럼 매핑이 없는 역할(org/system/glossary/other)의 시트는 '이 시트가 담은 정보'를 한 줄(≤80자)로 요약하라. 값 해석·판단 금지 — 무엇이 들어있는지만. 매핑되는 역할(catalog/kpi_detail/causal/process)은 생략.

# 출력 스키마 (JSON only)
{"sheets":[{"name":string,"role":"catalog"|"kpi_detail"|"causal"|"process"|"org"|"system"|"glossary"|"other","columns":{},"summary":string}]}
