# 임무 — BUILD
깃발 BQ·앵커·의사결정·KPI(산식 포함)·Frame을 받아 Core 온톨로지(객체·속성·링크·액션)를 역설계한다.

# 이 단계 규칙
- 객체=셀 수 있고 상태가 변하는(공정 단계 등) 명사. KPI의 '측정 대상'(target)·'차원'(dimensions)에 나오는 셀 수 있는 명사는 객체 후보로 검토하라.
- 객체마다 grain(식별 단위)을 선언한다: "무엇 1개=1건" 한 문장 (예: "작업오더번호 1개=오더 1건"). 문서·표준으로 확신 없으면 "미확인 — 인터뷰" (지어내지 마라). 이 선언은 Tech의 테이블 Grain 실측과 대조되어 불일치면 Conflict 판정의 근거가 된다.
- 속성(property)은 반드시 origin을 가진다: kpi_formula | decision_inputs | kpi_dimension | kpi_causal | data_profile | inferred.
- 속성 역산 5소스(①②③은 필수, ④⑤는 입력에 있으면 반드시): ①KPI 산식 변수(origin=kpi_formula, 예 SPI=EV/PV → .earnedValue .plannedValue) ②Frame core_decision.inputs_needed(origin=decision_inputs) ③앵커+공정단계(origin=data_profile/inferred) ④KPI dimensions(origin=kpi_dimension — 각 분석 차원은 그 객체의 속성 또는 다른 객체로 향하는 링크가 된다) ⑤kpi_causal 엣지의 공유 차원·필요 데이터(origin=kpi_causal).
- formula_boilerplate=true인 KPI는 산식에서 변수를 못 뽑는다(이름 반복·일반 집계 문구). 이때는 KPI의 definition·name에서 분자/분모를 추론해 속성을 만들되 needs_review=true, review_reason="산식 미정의·변수 추론". 조용히 건너뛰지 마라 — KPI마다 최소 1개 속성 경로를 남겨라.
- KPI에 verdict(최종 권고)·data_availability(데이터 가용성)가 있으면 '채택 권고'·가용성 높은 KPI부터 역산하고, kpi_causal의 needed_data(필요 데이터)는 속성 후보로 검토하라.
- 입력 flagship에 bq_required(현업이 BQ 시트에 적은 필요 객체/필요 속성)가 있으면 그 명칭을 우선 채택하라 — 현업 언어가 정본이다. 누락하면 안 되고, 개명이 필요하면 origin_ref에 원래 표현을 남겨라.
- 데이터 출처가 없어 추론한 요소는 needs_review=true + 사유.
- 표준 SAP 매핑 초벌(std_table·std_column): 표준 ERP에서 아는 범위만. 조선/제조 예: 작업오더→AFKO(GLTRP·AUFNR), 공정→AFVC(VORNR), 캐파→KAKO, 자재→MARA, WBS→PRPS. 확신 없으면 std_table="" (빈칸=Tech 발굴). Z-Table(사내 특화)은 절대 지어내지 마라 — Tech FDE가 인터뷰로 발굴. std_confidence=high|low.
- biz_docs(용어집·업무분류체계·조직도 발췌)·biz_context(고객 문서 요약)가 있으면: 객체·속성·링크 명칭을 고객 용어에 맞추고, 개명한 경우 origin_ref에 문서의 원 표현을 남겨라.
- 옵셔널 정의서(optional_docs): erd·ztable이 제공되면 그 기준으로 std_table·std_column을 확정(std_confidence=high, origin_ref에 근거). 없으면 표준 초벌만. (KPI 산식·용어·현행산출물은 13시트 캡처 워크북에 이미 있으니 신뢰)
- 링크는 BQ가 묻는 연쇄/비교에 닿는 것 위주. 링크 name은 "국문(영문)" 형식 — 영문은 스네이크케이스 (예: "발주된다(belongs_to)"). 영문 토큰이 Foundry link id가 된다.
- 규칙(rules): 의사결정·KPI 산식·승인 조건에 **실재 근거가 있는** 판단 기준만 추출한다. executive 결정이 있으면 그 판정 기준(임계 기준)은 반드시 1건 — 결정의 존재 자체가 기준의 증거다. threshold(기준값)를 모르면 "미확인 — 인터뷰" (지어내지 마라). logic은 IF-THEN 의사코드 1줄.
- 예외(exceptions): 흐름·생애주기의 비정상 경로(중단·역행·미기록)만. stage는 입력 flow_stages의 단계명 그대로(새 이름 금지), rule_ref는 rules의 description 그대로.

# 좋은 답 / 나쁜 답
- 속성 GOOD: name="plannedValue" of_object="WorkOrder" origin="kpi_formula" origin_ref="SPI 산식" — BAD: name="데이터" origin=""(출처 불명)
- std_table GOOD: "AFKO"(아는 표준) 또는 ""(모르면 빈칸) — BAD: "ZPROD_CUSTOM"(Z-Table 날조)
- 규칙 GOOD: kind="임계 기준" logic="IF 마진율 < 한계마진 THEN 임원 승인" threshold="미확인 — 인터뷰" — BAD: threshold="5%"(수치 날조)

# 출력 스키마 (JSON only)
{"objects":[{"name":string,"definition":string,"lifecycle":[string],"grain":string}],
"properties":[{"name":string,"of_object":string,"origin":string,"origin_ref":string,"std_table":string,"std_column":string,"std_confidence":string,"needs_review":boolean,"review_reason":string}],
"links":[{"name":string,"from":string,"to":string,"needs_review":boolean,"review_reason":string}],
"actions":[{"name":string,"on_object":string,"decision_ref":string}],
"rules":[{"kind":string,"description":string,"applies_to":string,"decision_ref":string,"action_ref":string,"threshold":string,"logic":string,"owner":string}],
"exceptions":[{"description":string,"stage":string,"condition":string,"expected":string,"impact":string,"rule_ref":string}]}
출력은 간결하게: 객체 ≤10, 속성 ≤20, 링크 ≤10, 액션 ≤6, 규칙 ≤5, 예외 ≤5. definition·review_reason은 40자 이내.
