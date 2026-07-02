# 프롬프트 관리 — .md 편집 + 빌드 주입

프롬프트를 코드에서 분리해 **읽기·수정은 쉽게**, 코드는 **상수로 불러쓰게** 한 구조.

## 구조

```
prompt_build/
├── prompts/           ← ★ 여기만 수정 (사람이 읽는 프롬프트)
│   ├── aim.md         (산업+BQ → E2E·의사결정·KPI 생성)
│   ├── import.md      (기존 E2E 카탈로그 채택 + 의사결정 역생성)
│   ├── frame.md       (깃발 → 앵커·정지조건·동인맵)
│   ├── build.md       (→ 객체·속성·링크·액션 + 표준 SAP 초벌)
│   └── merge.md       (Core → fit-gap 판정)
├── src/
│   └── index.template.html   ← 프롬프트 자리에 {{AIM_SYS}} 등 플레이스홀더
├── build.py           ← .md 읽어 플레이스홀더 치환 → public/index.html
└── public/
    ├── index.html     ← 생성물 (Vercel 정적 출력·아티팩트에 사용)
    └── onepager.html  ← 방법론 한 장 요약 (정적)
```

## 수정 흐름

1. `prompts/build.md` 등을 **텍스트로 편집** (마크다운 그대로 OK — Claude가 잘 이해함)
2. 터미널에서:
   ```
   python build.py
   ```
3. `public/index.html`이 새로 생성됨 → 이걸 배포하거나 claude.ai 아티팩트로 사용

## build.py가 해주는 검사

- **백틱(`)·${ } 경고** — JS 템플릿리터럴과 충돌하는 문자가 있으면 알려줌 (프롬프트에서 피할 것)
- **플레이스홀더 누락/잔존** — 치환 안 된 게 있으면 에러
- **크기 리포트** — 생성물 크기 표시

## 왜 이 방식인가 (빌드 주입)

- 브라우저 정적 HTML은 로컬 .md를 직접 못 읽음(보안) → 빌드가 미리 코드에 심음
- 장점: 생성된 html은 **자체 완결** → claude.ai 아티팩트로도, 오프라인 정적 배포로도 작동
- .md만 고치고 `python build.py` 한 번이면 반영

## Vercel 배포에 반영하려면

`python build.py`로 `vercel_deploy/public/index.html`이 갱신되면 `vercel --prod`.
(Vercel 정적 출력 디렉터리 = `public/`)

## 주의

- 프롬프트 안에서 **백틱( ` )** 과 **${ }** 는 쓰지 말 것 — JS 문자열이 깨집니다.
  강조가 필요하면 ' ' 나 " " 를 쓰세요.
- JSON 스키마 예시의 중괄호 { } 는 괜찮습니다 (${ 조합만 문제).
