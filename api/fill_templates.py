#!/usr/bin/env python3
"""
run.json -> 폴리시드 채움본 (서식 100% 보존, openpyxl)

사용법:
    python fill_templates.py run_P2S.json
산출(./filled/):
    capture_workbook_FILLED.xlsx   (13시트 캡처 워크북)
    tech_workbook_FILLED.xlsx      (Tech A·B, 프로파일링)
    merge_FILLED.xlsx              (조인표·공동리뷰)
    foundry_FILLED.xlsx            (Entities·Properties·Links·Actions)

블랭크 템플릿(같은 폴더): ontology_wave_IO_workbook.xlsx, tech_fde_prep_sheets.xlsx, merge_result_template.xlsx
브라우저 도구의 ⬇ run.json 을 입력으로 받는다. 도구 SheetJS와 달리 openpyxl이라 색·드롭다운·가이드가 그대로 보존된다.
"""
import sys, json, os, re
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "filled")
try:
    os.makedirs(OUT, exist_ok=True)   # 읽기전용 FS(Vercel)에서는 import 시 실패해도 무시 (index.py가 /tmp로 재설정)
except OSError:
    pass
FONT = "맑은 고딕"

def load_run(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def _status_col(ws):
    """헤더에서 '작성상태' 열 번호를 찾는다(없으면 None)."""
    for c in range(1, ws.max_column + 1):
        if str(ws.cell(1, c).value or "").strip() == "작성상태":
            return c
    return None

def is_locked(ws, r):
    """이 행이 '확정'이면 True — Frame/파이프라인이 덮으면 안 됨."""
    sc = _status_col(ws)
    if not sc:
        return False
    return str(ws.cell(r, sc).value or "").strip() == "확정"

def setv(ws, r, c, v, force=False):
    """기존 셀 서식 유지하며 값만 기록. 단, 그 행이 '확정'이면 보호(건너뜀).
    force=True면 작성상태 칸 자체를 갱신할 때 등 예외적으로 덮어씀."""
    if not force and is_locked(ws, r):
        return  # 확정 칸 보호 — 검증값 덮어쓰기 금지
    ws.cell(r, c).value = v

def who_str(cd):
    wo = cd.get("who_operates") or []
    if wo: return " + ".join(wo)
    return cd.get("who_approves") or cd.get("who_decides") or cd.get("who") or ""

def kebab(s):
    s = re.sub(r"[^a-z0-9가-힣]+", "-", (s or "").strip().lower())
    return s.strip("-") or "item"

def set_status(ws, r, val):
    """작성상태 칸 갱신 — 단, 이미 '확정'이면 건드리지 않음."""
    sc = _status_col(ws)
    if not sc:
        return
    if str(ws.cell(r, sc).value or "").strip() == "확정":
        return
    ws.cell(r, sc).value = val

def _prov_col(ws):
    for c in range(1, ws.max_column + 1):
        if str(ws.cell(1, c).value or "").strip() == "출처":
            return c
    return None

def set_prov(ws, r, val):
    c = _prov_col(ws)
    if c:
        setv(ws, r, c, val)

def clear_from(ws, start_row):
    """데이터 영역(start_row~끝)의 셀 값을 비운다 — 템플릿에 박힌 예시 행 제거(서식은 보존)."""
    for r in range(start_row, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            ws.cell(r, c).value = None

def _sheet(wb, key):
    """시트 탐색: exact → 숫자 prefix(예 '05_') → 정규화 포함. 템플릿 버전별 시트명 차이 방어."""
    if key in wb.sheetnames:
        return wb[key]
    pre = key.split("_")[0] + "_"
    for n in wb.sheetnames:
        if n.startswith(pre):
            return wb[n]
    k = re.sub(r"[^a-z0-9가-힣]", "", key.lower())
    for n in wb.sheetnames:
        if k and k in re.sub(r"[^a-z0-9가-힣]", "", n.lower()):
            return wb[n]
    return None

def _hcol(ws, pattern, header_row=1):
    """헤더 텍스트 정규식으로 열 번호 탐색(없으면 None) — 고정 열번호 대신 헤더 기준."""
    for c in range(1, ws.max_column + 1):
        if re.search(pattern, str(ws.cell(header_row, c).value or "")):
            return c
    return None

def _joinlist(v):
    if isinstance(v, list):
        return ", ".join(str(x) for x in v if x)
    return str(v or "")

def _nrm(s):
    return re.sub(r"[^a-z0-9가-힣]", "", str(s or "").lower())

def _res(resol, el, idx):
    """해소안 조회: 요소명 키(신규, 원장 기반) 우선 → 레거시 정수 키 폴백."""
    if not resol:
        return ""
    return resol.get(el) or resol.get(_nrm(el)) or resol.get(str(idx)) or ""

# ---------- 1) 캡처 워크북 (13시트, 서식 보존) — 단계 레이어링 ----------
def fill_capture(run):
    tpl = os.path.join(HERE, "ontology_wave_IO_workbook.xlsx")
    if not os.path.exists(tpl):
        print("  ⚠ 캡처 템플릿 없음 — 건너뜀"); return
    wb = load_workbook(tpl)
    m = run.get("meta", {})
    aim = run.get("aim") or {}
    fl = run.get("flagship") or {}
    fr, core = run.get("frame") or {}, run.get("core") or {}
    cd = fr.get("core_decision") or {}
    ex = fr.get("exec_decision") or {}
    stds = aim.get("standards_used") or []
    # 출처: 깃발 E2E 자체의 provenance 우선 (Import 채택=client_adopted). 없으면 표준 사용 여부로 추정.
    PROV = fl.get("provenance") or ("standard_generated" if stds else "client_adopted")

    # ═══ 레이어 A: AIM 시드 (골격) ═══
    # 00_프로젝트정보
    ws = _sheet(wb, "00_프로젝트정보")
    meta = {2: fl.get("name", ""), 3: m.get("bq", "") or fl.get("bq", ""), 4: m.get("industry", ""), 10: "Aim"}
    for r, v in meta.items(): setv(ws, r, 2, v)
    # 적용표준 (백본+1~3)
    for i, s in enumerate(stds[:8]):
        setv(ws, 12 + i, 2, (s.get("name", "") + " · " + s.get("covers", "")) if isinstance(s, dict) else str(s))

    # 01_이해관계자 ← who_combo (부서 조합)
    ws = _sheet(wb, "01_이해관계자")
    combo = fl.get("who_combo") or (cd.get("who_operates") or [])
    for i, dept in enumerate(combo[:15]):
        rid = "ST%02d" % (i + 1)
        setv(ws, 2 + i, 1, rid); setv(ws, 2 + i, 2, "현업"); setv(ws, 2 + i, 4, dept)
        set_prov(ws, 2 + i, PROV)
        # who_confidence 열
        for c in range(1, ws.max_column + 1):
            if str(ws.cell(1, c).value or "").strip() == "who신뢰도":
                setv(ws, 2 + i, c, "문서기반" if aim.get("who_from_taxonomy") else "추론")
        set_status(ws, 2 + i, "Aim시드")

    # 02_트리거시나리오 ← flow_stages (브라우저가 분해한 정규 배열 — 여기서는 소비만, 파싱 없음)
    #   구버전 run.json(flow_stages 없음)은 기존처럼 1행 시드 + '단계미분해' 표시
    ws = _sheet(wb, "02_트리거시나리오")
    stages = [s for s in (fl.get("flow_stages") or []) if str(s).strip()]
    c_do = _hcol(ws, r"하는\s*일")
    c_pre = _hcol(ws, r"선행"); c_post = _hcol(ws, r"후행")
    if len(stages) >= 2:
        for i, sname in enumerate(stages[:20]):
            r = 2 + i
            setv(ws, r, 1, "SC%02d" % (i + 1)); setv(ws, r, 2, sname)
            setv(ws, r, 3, "ST01")
            if c_do:
                setv(ws, r, c_do, sname)
            if c_pre and i > 0:
                setv(ws, r, c_pre, "SC%02d" % i)
            if c_post and i < len(stages) - 1:
                setv(ws, r, c_post, "SC%02d" % (i + 2))
            set_prov(ws, r, PROV); set_status(ws, r, "Aim시드")
    else:
        setv(ws, 2, 1, "SC01"); setv(ws, 2, 2, (stages[0] if stages else fl.get("name", "")))
        setv(ws, 2, 3, "ST01"); setv(ws, 2, 5, cd.get("trigger", "") or fl.get("flow", ""))
        if c_do and fl.get("flow"):
            setv(ws, 2, c_do, fl.get("flow", ""))   # E2E 흐름 원문 → '하는 일' 시드
        set_prov(ws, 2, PROV)
        set_status(ws, 2, "Aim시드·단계미분해" if fl.get("flow") else "Aim시드")

    # 03_의사결정 ← flagship.decisions (Aim) → 이후 Frame 덧칠
    #   col4(트리거 시나리오ID)는 "SC02 · 발동조건" 혼합형 — 템플릿에 트리거 텍스트 전용 열이 없어 FK와 병기
    ws = _sheet(wb, "03_의사결정")
    decs = list(fl.get("decisions") or [])
    if cd.get("name") and not any(d.get("name") == cd.get("name") for d in decs):
        decs.insert(0, cd)
    def _fk_trig(d):
        ref, trig = d.get("stage_ref", "") or "", d.get("trigger", "") or ""
        if ref and trig: return ref + " · " + trig
        return ref or trig
    for i, d in enumerate(decs[:20]):
        r = 2 + i
        setv(ws, r, 1, "DC%02d" % (i + 1)); setv(ws, r, 2, d.get("name", ""))
        setv(ws, r, 3, who_str(d)); setv(ws, r, 10, d.get("level", "operational"))
        setv(ws, r, 4, _fk_trig(d))
        set_prov(ws, r, PROV); set_status(ws, r, "Aim시드")

    # 05_역량질문 ← rough BQ
    ws = _sheet(wb, "05_Business Question")
    setv(ws, 2, 1, "CQ01"); setv(ws, 2, 2, fl.get("bq", "") or m.get("bq", "")); setv(ws, 2, 9, "SC01"); setv(ws, 2, 10, "KPI01")
    set_status(ws, 2, "Aim시드")

    # 08_KPI·차원 ← flagship.kpis (산식·단위·분석차원은 헤더 기준으로 기록)
    ws = _sheet(wb, "08_KPI·차원")
    c_def = _hcol(ws, r"정의|산식") or 4
    c_unit = _hcol(ws, r"단위") or 5
    c_dim = _hcol(ws, r"차원")
    for i, k in enumerate((fl.get("kpis") or [])[:15]):
        r = 2 + i
        formula = k.get("formula", "")
        if k.get("formula_boilerplate") and k.get("definition"):
            formula = k.get("definition", "")        # 보일러플레이트 산식이면 정의문이 더 유용
        setv(ws, r, 1, "KPI"); setv(ws, r, 2, k.get("name", "")); setv(ws, r, 3, k.get("name", ""))
        setv(ws, r, c_def, formula); setv(ws, r, c_unit, k.get("unit", ""))
        if c_dim:
            setv(ws, r, c_dim, _joinlist(k.get("dimensions")))
        setv(ws, r, 10, "1")
        set_prov(ws, r, PROV); set_status(ws, r, "Aim시드")

    # ═══ 레이어 B: FRAME 덧칠 (깊이 + 새 시트) ═══
    if fr:
        # 00: 현재단계 갱신
        setv(_sheet(wb, "00_프로젝트정보"), 10, 2, "Frame")
        # 03 심화: 핵심 의사결정 행에 트리거·필요입력·승인자·층위
        ws = _sheet(wb, "03_의사결정")
        # core_decision 행 찾기
        for r in range(2, ws.max_row + 1):
            nm = str(ws.cell(r, 2).value or "")
            if nm and nm == cd.get("name", ""):
                setv(ws, r, 4, _fk_trig(cd) or "SC01")                   # 트리거 시나리오 (발동 단계 FK + 조건)
                setv(ws, r, 5, ", ".join(cd.get("inputs_needed", []) or [dm2 for mm in (fr.get("driver_map") or []) if mm.get("decision") == nm for dm2 in (mm.get("drivers") or [])]))
                setv(ws, r, 3, who_str(cd))
                set_status(ws, r, "Frame반영")
            # exec_decision 행: 승인자
            if nm and nm == ex.get("name", ""):
                setv(ws, r, 10, "executive"); setv(ws, r, 11, ex.get("who_approves", ""))
                set_status(ws, r, "Frame반영")
        # exec_decision이 별도 행으로 없으면 추가
        if ex.get("name") and not any(str(ws.cell(r, 2).value or "") == ex.get("name") for r in range(2, ws.max_row + 1)):
            r = 2 + len(decs)
            setv(ws, r, 1, "DC%02d" % (len(decs) + 1)); setv(ws, r, 2, ex.get("name", ""))
            setv(ws, r, 3, ex.get("who_approves", "")); setv(ws, r, 10, "executive"); setv(ws, r, 11, ex.get("who_approves", ""))
            set_prov(ws, r, PROV); set_status(ws, r, "Frame반영")
        # 05 BQ 정교화 (flagship_bq)
        ws = _sheet(wb, "05_Business Question")
        if fr.get("flagship_bq"):
            setv(ws, 2, 2, fr.get("flagship_bq")); set_status(ws, 2, "Frame반영")
        # 07 용어집: 앵커 등록
        ws = _sheet(wb, "07_용어집")
        if fr.get("anchor_object"):
            setv(ws, 2, 1, fr.get("anchor_object")); setv(ws, 2, 2, kebab(fr.get("anchor_object")))
            setv(ws, 2, 3, "앵커(추적 대상)"); setv(ws, 2, 10, "1")
        # 11 성공기준 ← stop_condition (Frame이 처음 여는 시트)
        ws = _sheet(wb, "11_성공기준")
        setv(ws, 2, 1, "CR01"); setv(ws, 2, 2, "BQ 1개 실데이터 관통")
        setv(ws, 2, 3, ", ".join(k.get("name", "") for k in (fl.get("kpis") or [])[:3]))
        setv(ws, 2, 5, fr.get("stop_condition", ""))

    # ═══ 레이어 C: BUILD 덧칠 (용어집 객체·속성) ═══
    if core.get("objects"):
        setv(_sheet(wb, "00_프로젝트정보"), 10, 2, "Build")
        ws = _sheet(wb, "07_용어집")
        r = 3 if fr.get("anchor_object") else 2   # 앵커는 r2에 이미
        for o in core.get("objects", [])[:15]:
            if o.get("name") == fr.get("anchor_object"):
                continue
            setv(ws, r, 1, o.get("name", "")); setv(ws, r, 2, kebab(o.get("name", "")))
            setv(ws, r, 3, o.get("definition", "")); setv(ws, r, 6, "SAP"); setv(ws, r, 10, "1")
            r += 1

    # 08b_KPI인과 ← run.kpi_causal (원인KPI→영향KPI)
    s = _sheet(wb, "08b_KPI인과")
    if run.get("kpi_causal") and s is not None:
        for i, e in enumerate(run.get("kpi_causal")):
            g = lambda *ks: next((e[k] for k in ks if e.get(k) not in (None, "")), "")
            r = 2 + i
            setv(s, r, 1, g("cause_kpi", "cause")); setv(s, r, 2, g("effect_kpi", "effect"))
            setv(s, r, 3, g("relation", "rel", "rel_type")); setv(s, r, 4, g("direction", "dir"))
            setv(s, r, 5, g("strength")); setv(s, r, 6, g("shared_dimension", "shared_dim", "dimension"))
            setv(s, r, 7, g("verify_logic", "verify", "logic")); setv(s, r, 8, g("needed_data", "data"))
            setv(s, r, 9, g("priority", "prio")); set_prov(s, r, "client_adopted"); set_status(s, r, "Aim시드")
    out = os.path.join(OUT, "capture_workbook_FILLED.xlsx"); wb.save(out); print("  ✓", out)

# ---------- 3) Tech 워크북 (A·B 시드, 서식 보존) ----------
def fill_tech(run):
    tpl = os.path.join(HERE, "tech_fde_prep_sheets.xlsx")
    if not os.path.exists(tpl):
        print("  ⚠ Tech 템플릿 없음 — 건너뜀"); return
    wb = load_workbook(tpl)
    fr, core = run.get("frame") or {}, run.get("core") or {}
    cd = fr.get("core_decision") or {}
    fl = run.get("flagship") or {}
    # 시트 A: 고객 As-Is 프로세스 분석서가 있으면 그대로 자동 적재 (수기 전사 대체)
    #         없으면 현업 '분과'를 각각 한 행으로 시드 (조합을 + 로 합치지 않음 — Tech가 분과별로 개별 파악)
    ws = wb["A_업무·화면매핑"]; clear_from(ws, 4)
    asis = ((run.get("process_asis") or {}).get("rows")) or []
    if asis:
        for i, a in enumerate(asis[:3000]):
            r = 4 + i
            desc = a.get("desc", "") or ""
            if a.get("issue"):
                desc += (" · " if desc else "") + "이슈: " + a["issue"]
            for c, k in ((1, "dept"), (2, "bu"), (3, "l1"), (4, "l2"), (5, "l3"), (6, "l4"),
                         (7, "pi"), (8, "it"), (9, "system"), (10, "module"), (11, "l5"), (13, "tcode")):
                setv(ws, r, c, a.get(k, ""))
            setv(ws, r, 12, desc)
            setv(ws, r, 14, "As-Is 분석서"); setv(ws, r, 15, "자동적재·검증要")
    else:
        depts = []
        for d in (cd.get("who_operates") or []) + (fl.get("who_combo") or []):
            if d and d not in depts:
                depts.append(d)
        dec_ctx = ", ".join(([cd["name"]] if cd.get("name") else [])
                            + [m["decision"] for m in (fr.get("driver_map") or [])
                               if m.get("decision") and m["decision"] != cd.get("name")])
        c_sys = _hcol(ws, r"시스템", header_row=3)      # '관련시스템' 열 (헤더는 3행)
        sysstr = _joinlist(fl.get("systems"))            # 카탈로그의 시스템/데이터 관점 → 초벌 시드
        for i, dept in enumerate(depts or ["(현업 분과)"]):
            r = 4 + i
            setv(ws, r, 1, dept)                        # 분과명 — 각 분과 개별 행
            if dec_ctx:
                setv(ws, r, 12, "관련 의사결정: " + dec_ctx)   # L5설명(문맥 시드, Tech가 실제 L5로 교체)
            if c_sys and sysstr:
                setv(ws, r, c_sys, sysstr)
            setv(ws, r, 14, "현업"); setv(ws, r, 15, "FDE작성중")
    # 시트 C: 원천 시스템별 SoT·접근권한 — As-Is 분석서의 시스템 지형으로 초벌 시드 (Tech가 오너·접근 확인)
    if "C_원천·접근" in wb.sheetnames:
        ws = wb["C_원천·접근"]; clear_from(ws, 4)
        systems = []
        for a in asis:
            s0 = (a.get("system") or "").strip()
            if s0 and s0 not in systems:
                systems.append(s0)
        if not systems:
            s0 = _joinlist(fl.get("systems"))
            if s0:
                systems = [s0]
        for i, s0 in enumerate(systems[:15]):
            setv(ws, 4 + i, 1, s0); setv(ws, 4 + i, 13, "FDE작성중")

    # 시트 B: 속성·링크 → 매핑 Property + ★표준 SAP 초벌 (예상 테이블 2·확인 3·원천 4·표준/Z 5·Grain 6·예상 컬럼 7·확인 8, →매핑 22)
    # 예상=Agent 초벌 / 확인=Tech 실측 — 확인 열이 채워진 행만 실조인 근거 (전환율이 수렴 지표)
    # Merge Gap 합의('데이터 보강')된 요소는 '발굴대상' 우선순위로 표시 — Tech FDE의 작업지시가 된다
    ws = wb["B_데이터정합"]; clear_from(ws, 4)
    ledger = run.get("ledger") or {}
    gapset = {}
    for r0 in ((run.get("merge") or {}).get("rows") or []):
        if r0.get("type") in ("Gap", "Conflict"):
            gapset[_nrm(r0.get("el", ""))] = ""
    for k, L in ledger.items():
        if isinstance(L, dict) and L.get("resolution") == "데이터 보강(Tech)":
            gapset[_nrm(L.get("el", ""))] = str(L.get("resolution", ""))
    def _gap_of(*names):
        for n in names:
            if _nrm(n) in gapset:
                return True
        return False
    props = core.get("properties", [])
    seen_gap = set()
    for i, p in enumerate(props):
        r = 4 + i
        prop = p.get("of_object", "") + "." + p.get("name", "")
        st, sc = p.get("std_table", ""), p.get("std_column", "")
        is_gap = _gap_of(prop, p.get("name", ""))
        if is_gap:
            seen_gap.add(_nrm(prop)); seen_gap.add(_nrm(p.get("name", "")))
        setv(ws, r, 2, st); setv(ws, r, 4, "SAP(추정)" if st else ""); setv(ws, r, 5, "표준" if st else ""); setv(ws, r, 7, sc)
        setv(ws, r, 22, prop)
        setv(ws, r, 24, "★발굴대상(Gap 합의)" if is_gap else ("표준제시·확인要" if st else "미작성"))
        setv(ws, r, 25, ("Merge 합의: 데이터 보강 · " if is_gap else "") + "origin:" + (p.get("origin", "") or "") + (" · 표준초벌" if st else " · 원천 확인要(Z/Legacy/수작업)"))
    base = 4 + len(props)
    # 링크: 시트 D(관계맵)가 있으면 거기에 시드 — 링크는 컬럼이 아니라 관계이므로 전용 지면
    if "D_관계맵(링크)" in wb.sheetnames:
        wd = wb["D_관계맵(링크)"]; clear_from(wd, 4)
        for j, l in enumerate(core.get("links", [])):
            setv(wd, 4 + j, 1, l.get("name", ""))
            setv(wd, 4 + j, 6, l.get("from", "") + "→" + l.get("to", "") + " (Biz 링크)")
            setv(wd, 4 + j, 7, "미작성")
    else:
        for j, l in enumerate(core.get("links", [])):
            r = base + j
            setv(ws, r, 20, l.get("from", "") + "→" + l.get("to", "")); setv(ws, r, 22, l.get("name", ""))
            setv(ws, r, 24, "미작성"); setv(ws, r, 25, "관계(링크) · Z 발굴要")
        base = base + len(core.get("links", []))
    # 속성 목록에 없는 Gap 합의 요소(추정 판정 등)는 발굴 대상 행으로 추가
    r = base
    for k in gapset:
        if k and k not in seen_gap:
            el_name = next((str(L.get("el", "")) for kk, L in ledger.items() if kk == k and isinstance(L, dict)), k)
            setv(ws, r, 22, el_name); setv(ws, r, 24, "★발굴대상(Gap 합의)")
            setv(ws, r, 25, "Merge 합의: 데이터 보강 · 원천 미확보")
            r += 1
    out = os.path.join(OUT, "tech_workbook_FILLED.xlsx"); wb.save(out); print("  ✓", out)

# ---------- 4) Merge 결과 (새 워크북, 자체 서식) ----------
def style_header(ws, ncol, r=1):
    fill = PatternFill("solid", fgColor="12201F")
    for c in range(1, ncol+1):
        cell = ws.cell(r, c)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF", size=10)
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

def fill_merge(run):
    tpl = os.path.join(HERE, "merge_result_template.xlsx")
    mg = run.get("merge") or {}; rows = mg.get("rows")
    if not os.path.exists(tpl):
        print("  ⚠ Merge 템플릿 없음 — 건너뜀"); return
    if not rows:
        print("  · Merge 데이터 없음 — 건너뜀"); return
    wb = load_workbook(tpl)
    resol = mg.get("resolutions") or {}
    # 템플릿에 박힌 예시 행 제거 (데이터는 r4부터)
    for _sn in ["1_조인판정", "2_누락진단", "3_파생기회", "4_후속Action", "5_공동리뷰"]:
        if _sn in wb.sheetnames:
            clear_from(wb[_sn], 4)
    # 0_수렴이력 — 판정 회차별 Gap 감소 곡선 (계측 스냅샷, 케이스 스터디 근거)
    hist = run.get("metrics") or []
    if hist:
        hs = wb.create_sheet("0_수렴이력", 1)
        hs.append(["판정 회차", "시각", "모드", "비Match", "Gap", "Surplus", "Conflict", "해소 완료", "해소율(%)", "해소 라운드 수", "서명 여부", "확인 전환율(%)"])
        style_header(hs, 12)
        for h in hist:
            hs.append([h.get("n", ""), h.get("ts", ""), h.get("mode", ""), h.get("nonmatch", ""),
                       h.get("gap", ""), h.get("surplus", ""), h.get("conflict", ""),
                       h.get("resolved", ""), h.get("pct", ""), h.get("rounds", ""),
                       "서명" if h.get("signed") else "",
                       h.get("confirm", "") if h.get("confirm") is not None else ""])
        for col, w in zip("ABCDEFGHIJKL", [9, 21, 8, 8, 7, 8, 8, 9, 9, 12, 9, 12]):
            hs.column_dimensions[col].width = w
    # 1_조인판정
    s = wb["1_조인판정"]
    fb = {"Match": "종결→Foundry", "Gap": "넥→Build·Tech", "Surplus": "빅→Frame", "Conflict": "넥→Build·Tech"}
    for i, r in enumerate(rows):
        rr = 4 + i; t = r.get("type", "")
        setv(s, rr, 1, r.get("el", "")); setv(s, rr, 2, r.get("tech_ref", "")); setv(s, rr, 3, r.get("usability", ""))
        setv(s, rr, 4, t); setv(s, rr, 5, r.get("basis", "")); setv(s, rr, 6, fb.get(t, ""))
    # 2_누락진단 (Gap만)
    s = wb["2_누락진단"]; gi = 0
    for r in rows:
        if r.get("type") == "Gap":
            rr = 4 + gi; gi += 1
            setv(s, rr, 1, r.get("el", "")); setv(s, rr, 2, r.get("basis", "")); setv(s, rr, 7, "Z-Table 재발굴·수집개선"); setv(s, rr, 8, "Tech FDE")
    # 3_파생기회 (Surplus/파생만) — Agent 제안 포함
    s = wb["3_파생기회"]; di = 0
    for r in rows:
        if r.get("type") in ("Surplus", "파생"):
            rr = 4 + di; di += 1
            setv(s, rr, 1, r.get("tech_ref", "") or r.get("el", "")); setv(s, rr, 4, r.get("derive_suggest", "")); setv(s, rr, 8, "빅→Frame"); setv(s, rr, 9, "Biz FDE")
    # 4_후속Action (Match 제외 전부 큐로) — 해소안·상태는 요소명 키 원장 기준
    s = wb["4_후속Action"]; ai = 0
    stage = {"Gap": "Merge 해소 라운드(넥)", "Surplus": "Frame(빅)", "파생": "Frame(빅)", "Conflict": "Merge 해소 라운드(넥)"}
    who = {"Gap": "Tech", "Surplus": "Biz", "파생": "Biz", "Conflict": "공동"}
    ledger = run.get("ledger") or {}
    def _lstat(el):
        L = ledger.get(_nrm(el)) or {}
        st = str(L.get("status", "") or "")
        if "해소" in st or "완료" in st: return "완료"
        if L.get("resolution") and L.get("resolution") != "보류": return "합의"
        return ""
    for i, r in enumerate(rows):
        t = r.get("type", "")
        if t == "Match": continue
        rr = 4 + ai; ai += 1
        el = r.get("el", "")
        act = _res(resol, el, i) or r.get("derive_suggest", "") or ("데이터 보강" if t == "Gap" else "검토")
        setv(s, rr, 1, str(ai)); setv(s, rr, 2, el); setv(s, rr, 3, t)
        setv(s, rr, 4, act)
        setv(s, rr, 5, who.get(t, "공동")); setv(s, rr, 6, stage.get(t, "Merge 해소 라운드"))
        setv(s, rr, 7, _lstat(el) or ("완료" if _res(resol, el, i) else "미처리"))
    # 5_공동리뷰 (Match 제외) — 요소명 키
    s = wb["5_공동리뷰"]; ri = 0
    for i, r in enumerate(rows):
        if r.get("type") == "Match": continue
        rr = 4 + ri; ri += 1
        gap = r.get("type") == "Gap"
        el = r.get("el", "")
        rv = _res(resol, el, i)
        setv(s, rr, 1, el); setv(s, rr, 2, r.get("type", ""))
        setv(s, rr, 3, "이 속성 BQ에 필수? 대체?" if gap else "새 결정 가능?")
        setv(s, rr, 4, "보강 가능?" if gap else "품질 되나?")
        setv(s, rr, 5, rv); setv(s, rr, 7, "서명" if rv and rv != "보류" else "미서명")
    out = os.path.join(OUT, "merge_FILLED.xlsx"); wb.save(out); print("  ✓", out)

# ---------- 5) Foundry (Entities·Properties·Links·Actions) ----------
def fill_foundry(run):
    core = run.get("core") or {}
    if not core.get("objects"):
        print("  · Foundry: Build 데이터 없음 — 건너뜀"); return
    wb = Workbook()
    E = wb.active; E.title = "Entities"; E.append(["entity_id", "display_name", "description", "primary_key", "backing"])
    for o in core.get("objects", []):
        E.append([kebab(o.get("name", "")), o.get("name", ""), o.get("definition", ""), "", ""])
    P = wb.create_sheet("Properties"); P.append(["entity_id", "property_id", "display_name", "type", "source_ref", "backing_column", "flag"])
    for p in core.get("properties", []):
        P.append([kebab(p.get("of_object", "")), kebab(p.get("name", "")), p.get("name", ""), "string",
                  p.get("origin_ref", ""), "", "needs_review" if p.get("needs_review") else ""])
    L = wb.create_sheet("Links"); L.append(["link_id", "from_entity", "to_entity", "cardinality", "backing", "note"])
    for l in core.get("links", []):
        L.append([kebab(l.get("name", "")), kebab(l.get("from", "")), kebab(l.get("to", "")), "MANY_TO_ONE", "", ""])
    # ★ KPI 인과 link: 공유 Dimension을 link로 수렴
    for e in (run.get("kpi_causal") or []):
        dims = e.get("shared_dimension", "")
        L.append([kebab((e.get("cause_kpi", "") + "-" + e.get("effect_kpi", "")) or "kpi-causal"),
                  kebab(e.get("cause_kpi", "")), kebab(e.get("effect_kpi", "")),
                  "CAUSAL", dims, "KPI 인과: " + e.get("relation", "") + " " + e.get("direction", "") + " " + e.get("strength", "")])
    A = wb.create_sheet("Actions"); A.append(["action_id", "display_name", "type", "on_entity", "decision_ref"])
    for a in core.get("actions", []):
        A.append([kebab(a.get("name", "")), a.get("name", ""), "FUNCTION_BACKED", kebab(a.get("on_object", "")), a.get("decision_ref", "")])
    for ws in wb.worksheets: style_header(ws, ws.max_column)
    out = os.path.join(OUT, "foundry_FILLED.xlsx"); wb.save(out); print("  ✓", out)

# ---------- 6) KPI 인과맵 (standalone, 자체 서식) ----------
def fill_kpi_causal(run):
    edges = run.get("kpi_causal") or []
    kpis = (run.get("flagship") or {}).get("kpis") or []
    if not edges and not kpis:
        print("  · KPI 인과 데이터 없음 — 건너뜀"); return
    wb = Workbook()
    K = wb.active; K.title = "②KPI_메타"
    K.append(["KPI 명", "산식", "단위", "인과역할", "관련 Dimension", "데이터 가용성", "검증 상태"]); style_header(K, 7)
    for k in kpis:
        K.append([k.get("name", ""), k.get("formula", ""), k.get("unit", ""),
                  k.get("causal_role", ""), k.get("dimensions", ""), k.get("data_availability", ""), k.get("verify", "")])
    for col, w in zip("ABCDEFG", [18, 24, 7, 11, 16, 11, 11]): K.column_dimensions[col].width = w
    M = wb.create_sheet("KPI_인과맵")
    M.append(["원인 KPI", "영향 KPI", "관계 유형", "방향", "강도", "공유 Dimension (→링크)", "검증 로직", "필요 데이터", "우선순위"]); style_header(M, 9)
    for e in edges:
        g = lambda *keys: next((e[k] for k in keys if e.get(k) not in (None, "")), "")
        M.append([g("cause_kpi", "cause"), g("effect_kpi", "effect"),
                  g("relation", "rel", "rel_type"), g("direction", "dir"),
                  g("strength"), g("shared_dimension", "shared_dim", "dimension"),
                  g("verify_logic", "verify", "logic"), g("needed_data", "data"), g("priority", "prio")])
    for col, w in zip("ABCDEFGHI", [16, 16, 13, 8, 7, 20, 26, 22, 9]): M.column_dimensions[col].width = w
    out = os.path.join(OUT, "kpi_causal_FILLED.xlsx"); wb.save(out); print("  ✓", out)

def fill_foundry_OLD_REMOVED(run):
    pass

def main():
    if len(sys.argv) < 2:
        print("사용법: python fill_templates.py run.json"); sys.exit(1)
    run = load_run(sys.argv[1])
    print("run.json 로드 ·", run.get("meta", {}).get("industry", ""), "/", (run.get("flagship") or {}).get("code", ""))
    print("폴리시드 채움본 생성 (서식 보존):")
    fill_capture(run); fill_tech(run); fill_merge(run); fill_foundry(run)
    print("완료 →", OUT)

if __name__ == "__main__":
    main()
