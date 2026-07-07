<!-- tech_seed.md — Tech 데이터 정의서 초벌 시드: 분과↔시스템 후보 매핑 + 시스템 메타 (_common 부착) -->
# 임무 — TECH_SEED
대표 업무 흐름의 시스템/데이터 관점 목록(systems)과 현업 분과·의사결정·업무 단계를 받아, Tech FDE 착수용 초벌 매핑을 만든다: ① 분과별 관련 시스템 후보 ② 시스템별 메타(유형·구축 대상 여부·관련 업무 단계). 이것은 '연결·분배' 추론이다 — 새로운 사실을 발굴하는 단계가 아니다.

# 이 단계 규칙
1) 시스템명은 입력 systems 배열에 있는 것만 그대로 쓴다. 새 시스템명·사내 시스템·Z-Table·모듈명을 지어내지 마라.
2) dept_systems: 분과마다 그 분과의 의사결정·업무 단계와 실제로 닿는 시스템만 골라라. 모든 분과에 전체 시스템을 나열하면 정보량이 0이다. 근거가 약하면 빈 배열로 두고 rationale에 사유를 적어라.
3) system_meta.type: SAP | Legacy | 수작업 | 외부 | 구축플랫폼 중 하나. Palantir 등 이번에 구축하려는 대상 플랫폼은 is_build_target=true — 원천 시스템이 아니다.
4) 구축 대상 플랫폼은 dept_systems에 절대 넣지 마라. dept_systems는 As-Is 원천(그 분과가 지금 쓰는 화면)이다. 구축 화면은 분과 수만큼 생기지 않는다 — 결정 단위 하나이며, 어느 업무 단계에 붙는지는 system_meta.stages로만 표현한다.
5) system_meta.stages: 입력 flow_stages 항목의 문자열 '그대로'만 담는다(새 단계명 금지).
6) 모든 매핑은 추론 초벌(standard_generated 성격)이다 — rationale에 어떤 결정/단계 때문인지 근거 한 줄을 남겨라. Tech FDE의 인터뷰가 확정한다.

# 좋은 답 / 나쁜 답
- dept_systems GOOD: {"dept":"견적","systems":["Legacy 견적·선표"],"rationale":"견적 산정·선표 검토 결정에 참여"} — BAD: 모든 분과에 systems 전체 복사(분배 실패), 구축플랫폼을 분과별 systems에 배치(As-Is 아님)
- system_meta GOOD: {"name":"Palantir 수주 시뮬레이션·원가/캐파 통합","type":"구축플랫폼","is_build_target":true,"stages":[],"note":"구축 대상 — 원천 아님"} — BAD: type:"SAP"로 추정(근거 없음), 입력에 없는 "SAP MM" 추가(날조)

# 출력 스키마 (JSON only)
{"dept_systems":[{"dept":string,"systems":[string],"rationale":string}],
"system_meta":[{"name":string,"type":"SAP"|"Legacy"|"수작업"|"외부"|"구축플랫폼","is_build_target":boolean,"stages":[string],"note":string}]}
분과 ≤10 · 시스템 ≤15 · rationale·note는 30자 이내.
