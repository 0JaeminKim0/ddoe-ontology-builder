#!/usr/bin/env python3
# build.py — prompts/*.md 를 읽어 src/index.template.html 의 플레이스홀더에 주입 → public/index.html 생성
#
# 사용법:  python build.py
# 프롬프트를 수정하려면 prompts/*.md 만 고치고 이 스크립트를 다시 실행하면 됩니다.

import os, re, sys

# Windows 콘솔(cp949)에서도 ✓/⚠ 등 유니코드 출력이 깨지지 않도록
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPTS = os.path.join(HERE, "prompts")
TEMPLATE = os.path.join(HERE, "src", "index.template.html")
OUT = os.path.join(HERE, "public", "index.html")

# 플레이스홀더 이름 ↔ .md 파일 매핑 (_common.md 공통 접두)
MAP = {
    "AIM_SYS": "aim.md",
    "IMPORT_SYS": "import.md",
    "FRAME_SYS": "frame.md",
    "BUILD_SYS": "build.md",
    "MERGE_SYS": "merge.md",
    "MAP_SYS": "map.md",
    "REBUILD_SYS": "rebuild.md",
    "TECH_SEED_SYS": "tech_seed.md",
}

# 단독 주입 (_common.md 미부착) — CQ 심문 에이전트는 FDE 정체성을 몰라야 한다(블라인드 테스트)
# AGENT_SYS: 운영 에이전트(tool use 대화형) — 생성 파이프라인 규칙(_common)과 무관
STANDALONE = {
    "CQ_SYS": "cq.md",
    "AGENT_SYS": "agent.md",
    "DASHSPEC_SYS": "dashspec.md",   # 고객 공유 대시보드 구성 스펙 (LLM은 구성만 — 조립은 dashboard_shell)
    "DOCCLASS_SYS": "docclass.md",   # Aim 통합 업로드 문서 판별·추출 (역할 분류 + digest)
    "UXSPEC_SYS": "uxspec.md",       # 고객 UI/UX 기준서 구조화 (agent.html과 공용)
}

# 고객 공유 대시보드 셸 — 원본 그대로 복사 (토큰 치환은 브라우저 생성 시점에)
SHELL_SRC = os.path.join(HERE, "src", "dashboard.template.html")
SHELL_OUT = os.path.join(HERE, "public", "dashboard_shell.html")

# Agent 대시보드 번들 (agent.html + 공유 코어 + 데모 run)
AGENT_TEMPLATE = os.path.join(HERE, "src", "agent.template.html")
AGENT_OUT = os.path.join(HERE, "public", "agent.html")
CORE_SRC = os.path.join(HERE, "src", "agent_core.js")
CORE_OUT = os.path.join(HERE, "public", "agent_core.js")
DEMO_SRC = os.path.join(HERE, "src", "demo_run_P2C.json")
DEMO_OUT = os.path.join(HERE, "public", "demo", "run_P2C.json")

def load_prompt(fname):
    path = os.path.join(PROMPTS, fname)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    # 상단의 <!-- 주석 --> 안내줄 제거 (실제 프롬프트만 남김)
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith("<!--")]
    body = "\n".join(lines).strip()
    return body

def compose(fname):
    # 공통 헤더(_common.md) + 단계 특화(fname) 를 합쳐 최종 SYS 프롬프트로
    common = load_prompt("_common.md")
    stage = load_prompt(fname)
    body = common + "\n\n" + stage
    problems = []
    if "`" in body:
        problems.append("백틱(`) 포함 — JS 문자열이 깨집니다")
    if "${" in body:
        problems.append("${ 포함 — JS 템플릿 보간과 충돌합니다")
    if problems:
        print(f"  ⚠ {fname}: " + " / ".join(problems))
    return body, problems

def main():
    if not os.path.exists(TEMPLATE):
        print("✗ 템플릿 없음:", TEMPLATE); sys.exit(1)
    html = open(TEMPLATE, encoding="utf-8").read()

    any_problem = False
    for var, fname in MAP.items():
        if not os.path.exists(os.path.join(PROMPTS, fname)):
            print(f"✗ 프롬프트 파일 없음: prompts/{fname}"); sys.exit(1)
        body, problems = compose(fname)
        any_problem = any_problem or bool(problems)
        placeholder = "{{" + var + "}}"
        if placeholder not in html:
            print(f"✗ 템플릿에 플레이스홀더 없음: {placeholder}"); sys.exit(1)
        html = html.replace(placeholder, body)
        print(f"  ✓ {var}  ← _common.md + prompts/{fname}  ({len(body)}자)")

    for var, fname in STANDALONE.items():
        if not os.path.exists(os.path.join(PROMPTS, fname)):
            print(f"✗ 프롬프트 파일 없음: prompts/{fname}"); sys.exit(1)
        body = load_prompt(fname)
        if "`" in body or "${" in body:
            print(f"  ⚠ {fname}: 백틱/${{ 포함 — JS 문자열이 깨집니다"); any_problem = True
        placeholder = "{{" + var + "}}"
        if placeholder not in html:
            print(f"✗ 템플릿에 플레이스홀더 없음: {placeholder}"); sys.exit(1)
        html = html.replace(placeholder, body)
        print(f"  ✓ {var}  ← prompts/{fname} (단독 — _common 미부착)  ({len(body)}자)")

    # 남은 플레이스홀더 검사
    leftover = re.findall(r"\{\{\w+_SYS\}\}", html)
    if leftover:
        print("✗ 치환 안 된 플레이스홀더:", leftover); sys.exit(1)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(html)

    # ── Agent 대시보드 — agent.html 조판 + 코어·데모 번들 복사
    if os.path.exists(AGENT_TEMPLATE):
        import shutil
        ahtml = open(AGENT_TEMPLATE, encoding="utf-8").read()
        abody = load_prompt("agent.md")
        if "{{AGENT_SYS}}" not in ahtml:
            print("✗ agent 템플릿에 {{AGENT_SYS}} 없음"); sys.exit(1)
        ahtml = ahtml.replace("{{AGENT_SYS}}", abody)
        # UX 기준 추출 프롬프트 (agent.html 부합 매트릭스용 — 목업 생성은 index Prove의 Dashboard 생성으로 이관)
        if "{{UXSPEC_SYS}}" in ahtml:
            ahtml = ahtml.replace("{{UXSPEC_SYS}}", load_prompt("uxspec.md"))
        left = re.findall(r"\{\{\w+_SYS\}\}", ahtml)
        if left:
            print("✗ agent.html 치환 안 됨:", left); sys.exit(1)
        open(AGENT_OUT, "w", encoding="utf-8").write(ahtml)
        shutil.copyfile(CORE_SRC, CORE_OUT)
        if os.path.exists(SHELL_SRC):
            shutil.copyfile(SHELL_SRC, SHELL_OUT)
            print(f"  ✓ public/dashboard_shell.html (고객 공유 대시보드 셸)")
        os.makedirs(os.path.dirname(DEMO_OUT), exist_ok=True)
        if os.path.exists(DEMO_SRC):
            shutil.copyfile(DEMO_SRC, DEMO_OUT)
        print(f"  ✓ public/agent.html ({len(ahtml)//1024}KB) + agent_core.js + demo/run_P2C.json")

    print(f"\n{'⚠ 경고 있음 — 위 확인' if any_problem else '✓'} 생성: public/index.html ({len(html)//1024}KB)")
    print("  → public/ 이 Vercel 정적 출력 디렉터리입니다. 이후 `vercel --prod` 하세요.")

if __name__ == "__main__":
    main()
