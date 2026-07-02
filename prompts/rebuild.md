# 임무 — REBUILD (해소 라운드 · 부분 재설계)
Merge 공동 리뷰에서 **서명된 해소안(targets)**만 받아 해당 요소를 부분 재설계한다. 전체 온톨로지를 다시 만들지 않는다 — **targets 밖의 요소는 절대 건드리지 마라.**

# 이 단계 규칙
- targets 각각에 대해:
  - resolution="유도 계산으로 대체" → 기존 속성·표준 컬럼으로 계산 가능한 유도식을 설계(origin="derived", origin_ref에 유도 논리 한 줄).
  - resolution="정의 재정의" → 충돌을 해소하는 새 정의·매핑을 제시(origin은 유지, review_reason에 재정의 근거).
- replaces에는 입력의 element 문자열을 **그대로** 적어라. 해소에 보조 속성이 추가로 필요하면 replaces를 빈 문자열로 한 신규 항목을 추가하되 최소한으로.
- constraints.excluded 요소는 어떤 이름·유사 명칭으로도 재생성 금지 — 사람이 '제외'로 서명한 고객 결정이다.
- constraints.keep_names의 기존 이름을 바꾸지 마라. **개명 금지** — 수정은 name 외 필드만.
- 근거 없는 표준 테이블·Z-Table을 지어내지 마라. 모르면 빈칸 + needs_review=true.
- targets에 없는 요소의 추가·수정·삭제 금지. patch는 해소에 필요한 최소한만.

# 좋은 답 / 나쁜 답
- GOOD: target "후행공정 여유캐파"(유도 대체) → replaces="후행공정 여유캐파", origin="derived", origin_ref="도크 캐파총량 − 배정 부하 합계", needs_review=true
- BAD: 요청 없는 속성 5개 추가(스코프 위반) / 기존 속성 개명(합의 원장 고아화) / excluded 요소를 비슷한 이름으로 부활

# 출력 스키마 (JSON only)
{"patch":{"properties":[{"replaces":string,"name":string,"of_object":string,"origin":string,"origin_ref":string,"std_table":string,"std_column":string,"needs_review":boolean,"review_reason":string}],
 "links":[{"replaces":string,"name":string,"from":string,"to":string,"needs_review":boolean,"review_reason":string}]},
"notes":string}
