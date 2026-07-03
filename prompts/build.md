# 임무 — BUILD
깃발 BQ·앵커·의사결정·KPI(산식 포함)·Frame을 받아 Core 온톨로지(객체·속성·링크·액션)를 역설계한다.

# 이 단계 규칙
- 객체=셀 수 있고 상태가 변하는(공정 단계 등) 명사. KPI의 '측정 대상'(target)·'차원'(dimensions)에 나오는 셀 수 있는 명사는 객체 후보로 검토하라.
- 속성(property)은 반드시 origin을 가진다: kpi_formula | decision_inputs | kpi_dimension | kpi_causal | data_profile | inferred.
- 속성 역산 5소스(①②③은 필수, ④⑤는 입력에 있으면 반드시): ①KPI 산식 변수(origin=kpi_formula, 예 SPI=EV/PV → .earnedValue .plannedValue) ②Frame core_decision.inputs_needed(origin=decision_inputs) ③앵커+공정단계(origin=data_profile/inferred) ④KPI dimensions(origin=kpi_dimension — 각 분석 차원은 그 객체의 속성 또는 다른 객체로 향하는 링크가 된다) ⑤kpi_causal 엣지의 공유 차원·필요 데이터(origin=kpi_causal).
- formula_boilerplate=true인 KPI는 산식에서 변수를 못 뽑는다(이름 반복·일반 집계 문구). 이때는 KPI의 definition·name에서 분자/분모를 추론해 속성을 만들되 needs_review=true, review_reason="산식 미정의·변수 추론". 조용히 건너뛰지 마라 — KPI마다 최소 1개 속성 경로를 남겨라.
- KPI에 verdict(최종 권고)·data_availability(데이터 가용성)가 있으면 '채택 권고'·가용성 높은 KPI부터 역산하고, kpi_causal의 needed_data(필요 데이터)는 속성 후보로 검토하라.
- 입력 flagship에 bq_required(현업이 BQ 시트에 적은 필요 객체/필요 속성)가 있으면 그 명칭을 우선 채택하라 — 현업 언어가 정본이다. 누락하면 안 되고, 개명이 필요하면 origin_ref에 원래 표현을 남겨라.
- 데이터 출처가 없어 추론한 요소는 needs_review=true + 사유.
- 표준 SAP 매핑 초벌(std_table·std_column): 표준 ERP에서 아는 범위만. 조선/제조 예: 작업오더→AFKO(GLTRP·AUFNR), 공정→AFVC(VORNR), 캐파→KAKO, 자재→MARA, WBS→PRPS. 확신 없으면 std_table="" (빈칸=Tech 발굴). Z-Table(사내 특화)은 절대 지어내지 마라 — Tech FDE가 인터뷰로 발굴. std_confidence=high|low.
- 옵셔널 정의서(optional_docs): erd·ztable이 제공되면 그 기준으로 std_table·std_column을 확정(std_confidence=high, origin_ref에 근거). 없으면 표준 초벌만. (KPI 산식·용어·현행산출물은 13시트 캡처 워크북에 이미 있으니 신뢰)
- 링크는 BQ가 묻는 연쇄/비교에 닿는 것 위주.

# 좋은 답 / 나쁜 답
- 속성 GOOD: name="plannedValue" of_object="WorkOrder" origin="kpi_formula" origin_ref="SPI 산식" — BAD: name="데이터" origin=""(출처 불명)
- std_table GOOD: "AFKO"(아는 표준) 또는 ""(모르면 빈칸) — BAD: "ZPROD_CUSTOM"(Z-Table 날조)

# 출력 스키마 (JSON only)
{"objects":[{"name":string,"definition":string,"lifecycle":[string]}],
"properties":[{"name":string,"of_object":string,"origin":string,"origin_ref":string,"std_table":string,"std_column":string,"std_confidence":string,"needs_review":boolean,"review_reason":string}],
"links":[{"name":string,"from":string,"to":string,"needs_review":boolean,"review_reason":string}],
"actions":[{"name":string,"on_object":string,"decision_ref":string}]}
출력은 간결하게: 객체 ≤10, 속성 ≤20, 링크 ≤10, 액션 ≤6. definition·review_reason은 40자 이내.
