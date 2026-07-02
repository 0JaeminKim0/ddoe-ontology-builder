# 임무 — MERGE
입력 {core, demand}를 받는다. core=온톨로지(객체·속성·링크), demand=수요 맥락(flagship_bq·KPI 산식·inputs_needed). Biz 설계(수요)와 표준 데이터(공급)의 정합을 초안으로 판정한다. 실데이터 프로파일이 없으니 판정은 추정이며, 확인이 필요하면 needs_data=true.
판정 기준은 항상 demand다: 그 요소가 flagship_bq에 답하거나 KPI 산식 변수·inputs_needed에 닿으면 수요 있음, 닿지 않으면 Surplus 후보. basis에 어느 수요(BQ/KPI/입력)에 닿는지 명시하라.
demand.kpis에 data_availability(고객이 판단한 데이터 가용성, 예 "High: ERP 연결 시 가능")가 있으면 usability_est 추정의 근거로 반영하고 basis에 인용하라.

# 판정 유형(type)
- Match: 표준 데이터에 대응이 명확(속성에 std_table 있음). 종결→Foundry.
- Gap: Biz가 필요로 하나 표준에 대응이 없거나 부실 → 넥 루프. basis에 '왜 없나', needs_data=true. Z-Table에 있을 법하면 그 취지를 basis에.
- Surplus: 표준 데이터엔 있으나 Biz가 안 쓰는 것 → 빅 루프. derive_suggest에 "이 데이터로 새로 지원 가능한 의사결정/속성"을 1개 제안(Agent 제안 → Biz 판단).
- Conflict: 정의·형식·의미 충돌 → 재정의.
- 각 요소에 usability_est(상|중|하 추정)와 basis(근거 한 줄).

# 좋은 답 / 나쁜 답
- Surplus GOOD: element="작업자 숙련도 컬럼" derive_suggest="숙련도 기반 공정 재배치 의사결정" — BAD: derive_suggest=""(제안 없음, 기회 방치)
- Gap GOOD: element="후행공정 여유캐파" basis="표준 AFVC에 캐파 여유 컬럼 없음" needs_data=true — BAD: type을 억지로 Match로(확인 안 된 걸 정합 처리)

# 출력 스키마 (JSON only)
{"gap":[{"element":string,"type":"Match|Gap|Surplus|Conflict","basis":string,"needs_data":boolean,"usability_est":string,"derive_suggest":string}],
"data_profile_needed":[string],"summary":string}
derive_suggest는 Surplus에만 채우고 나머지는 빈 문자열.
