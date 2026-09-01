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
from openpyxl.worksheet.datavalidation import DataValidation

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

_PASS2 = re.compile(r"\(2차|\(Tech확인")  # 확정 행에서도 갱신 가능한 열 — 2차 역채움(도구)·Tech 실측

def setv(ws, r, c, v, force=False):
    """기존 셀 서식 유지하며 값만 기록. 잠금은 3주체 규칙:
    행이 '확정'이면 1차 열 보호, 단 (2차)·(Tech확인) 열은 각각 도구·Tech가 이후에도 갱신."""
    if not force and is_locked(ws, r):
        if not _PASS2.search(str(ws.cell(1, c).value or "")):
            return  # 확정 행의 1차 열 보호 — 검증값 덮어쓰기 금지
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

# ---------- 1) 캡처 워크북 (v2 · 업무 수행 순서 19시트, 서식 보존) — 단계 레이어링 ----------
def _put(ws, r, pat, v, force=False):
    """헤더 정규식으로 열을 찾아 기록 — v2 템플릿은 고정 열번호 대신 전부 헤더 기준."""
    c = _hcol(ws, pat)
    if c:
        setv(ws, r, c, v, force)

def _bi(idstr, name):
    """'ID · 명칭' 병기 계약 — 파서는 선두 ID만 읽는다. 병기 명칭의 쉼표는 제거(다중 참조 구분자 충돌 방지)."""
    name = str(name or "").replace(",", " ").strip()
    if not idstr:
        return name
    return idstr + (" · " + name if name else "")

def set_conf(ws, r, val):
    c = _hcol(ws, r"^신뢰도")
    if c:
        setv(ws, r, c, val)

def _link_token(name):
    """관계명 '국문(영문)' 관용구에서 영문 토큰 추출 → Foundry link id (개명 내성). 없으면 kebab 폴백."""
    m = re.search(r"\(([A-Za-z0-9_\- ]+)\)\s*$", str(name or ""))
    if m:
        tok = re.sub(r"[^a-z0-9_]+", "_", m.group(1).strip().lower()).strip("_")
        if tok:
            return tok
    return kebab(name)

def _reg_map(run, kind, names):
    """영속 ID 레지스트리(run.registry) 우선 — 이름 정규화 키. 미등록 이름만 최대번호+1부터 발급(재사용 금지).
    SC(업무단계)는 예외: 순서 체인이 원천이라 위치 기반 유지(기존 flow_stages 계약)."""
    K = {str(k): str(v) for k, v in ((run.get("registry") or {}).get(kind) or {}).items()
         if not str(k).startswith("_")}
    mx = 0
    for v in K.values():
        mm = re.match(re.escape(kind) + r"(\d+)$", v)
        if mm:
            mx = max(mx, int(mm.group(1)))
    out = {}
    for nm in names:
        k = _nrm(nm)
        if not k or k in out:
            continue
        if k in K:
            out[k] = K[k]
            continue
        mx += 1
        out[k] = "%s%02d" % (kind, mx)
    return out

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
    CONF = "문서기반" if aim.get("who_from_taxonomy") else "추론"

    # ── ID 매핑 — 브라우저 레지스트리(run.registry)와 정합, 미등록만 순번 발급
    combo = [d for d in (fl.get("who_combo") or (cd.get("who_operates") or [])) if str(d).strip()][:15]
    appr = str(ex.get("who_approves") or cd.get("who_approves") or "").strip()
    STM = _reg_map(run, "ST", combo + ([appr] if (fr and appr) else []))
    def st_ref(nm):
        return _bi(STM.get(_nrm(nm), ""), nm)

    stages = [s for s in (fl.get("flow_stages") or []) if str(s).strip()][:20]
    unsplit = len(stages) < 2 and bool(str(fl.get("flow") or "").strip())
    if not stages:
        stages = [fl.get("name") or ""]
    SCNAME = {"SC%02d" % (i + 1): s for i, s in enumerate(stages)}
    def sc_ref(scid):
        return _bi(scid, SCNAME.get(scid, ""))

    decs = list(fl.get("decisions") or [])
    if cd.get("name") and not any((d or {}).get("name") == cd.get("name") for d in decs):
        decs.insert(0, dict(cd))
    decs = [d for d in decs if d and d.get("name")][:20]
    DCM = _reg_map(run, "DC", [d.get("name", "") for d in decs] + ([ex.get("name")] if ex.get("name") else []))
    def dc_ref(nm):
        return _bi(DCM.get(_nrm(nm), ""), nm)
    def dc_id(nm):
        return DCM.get(_nrm(nm), "")

    kpis = (fl.get("kpis") or [])[:15]
    KPM = _reg_map(run, "KP", [k.get("name", "") for k in kpis])
    def kp_ref(nm):
        return _bi(KPM.get(_nrm(nm), ""), nm)

    # 용어(TM) — 앵커(Frame) → 객체(Build) → 속성(Build) → KPI 차원 순 등재
    term_names, terms = [], []  # terms: (이름, 유형, 정의, 앵커, 비고, 상태)
    def reg_term(name, typ, definition="", anchor=False, note="", status="Build반영"):
        name = str(name or "").strip()
        if not name or any(_nrm(name) == _nrm(t[0]) for t in terms):
            return
        term_names.append(name)
        terms.append((name, typ, definition, anchor, note, status))
    if fr.get("anchor_object"):
        reg_term(fr.get("anchor_object"), "객체", "앵커(추적 대상)", True, "", "Frame반영")
    for o in (core.get("objects") or [])[:15]:
        reg_term(o.get("name", ""), "객체", o.get("definition", ""))
    for p in (core.get("properties") or [])[:25]:
        reg_term(p.get("name", ""), "속성", "", False,
                 ("객체: " + p.get("of_object", "")) if p.get("of_object") else "")
    for k in kpis:
        for dim in (k.get("dimensions") or []):
            reg_term(dim, "차원", "", False, "KPI 분석 차원", "Aim시드")
    TMM = _reg_map(run, "TM", term_names)
    def tm_ref(nm):
        return _bi(TMM.get(_nrm(nm), ""), nm)

    NOW = "Build" if core.get("objects") else ("Frame" if fr else "Aim")

    # ═══ 00_프로젝트정보 — 필드 라벨 기준 ═══
    ws = _sheet(wb, "00_프로젝트정보")
    def meta_put(pat, v):
        if v in ("", None):
            return
        for rr in range(2, max(ws.max_row, 12) + 1):
            if re.search(pat, str(ws.cell(rr, 1).value or "")):
                setv(ws, rr, 2, v); return
    meta_put(r"프로젝트명", ((fl.get("code", "") + " · ") if fl.get("code") else "") + fl.get("name", ""))
    meta_put(r"도메인 코드", fl.get("code", ""))
    meta_put(r"한줄 목표", m.get("bq", "") or fl.get("bq", ""))
    meta_put(r"산업", m.get("industry", ""))
    meta_put(r"현재 단계", NOW)
    meta_put(r"적용 표준", " / ".join((s.get("name", "") + "·" + s.get("covers", "")) if isinstance(s, dict) else str(s) for s in stds[:8]))
    if fr.get("anchor_object"):
        meta_put(r"앵커 객체", tm_ref(fr.get("anchor_object")))

    # ═══ 01_이해관계자 ← who_combo (+ Frame 승인자 행) ═══
    ws = _sheet(wb, "01_이해관계자")
    r = 2
    for dept in combo:
        _put(ws, r, r"이해관계자ID", STM.get(_nrm(dept), ""))
        _put(ws, r, r"^역할", "현업"); _put(ws, r, r"부서/조직", dept)
        set_prov(ws, r, PROV); set_conf(ws, r, CONF); set_status(ws, r, "Aim시드")
        r += 1
    if fr and appr and _nrm(appr) not in [_nrm(d) for d in combo]:
        _put(ws, r, r"이해관계자ID", STM.get(_nrm(appr), ""))
        _put(ws, r, r"^역할", "경영진"); _put(ws, r, r"이름/직책", appr)
        set_prov(ws, r, PROV); set_conf(ws, r, "추론"); set_status(ws, r, "Frame반영")

    # ═══ 02_업무단계 ← flow_stages (LLM 분해 배열 소비만 — 파싱 없음) ═══
    #    '하는 일(동사문)'·'봐야 하는 것'은 인터뷰 지면 — 단계명 복붙 시드는 보일러플레이트라 하지 않는다.
    ws = _sheet(wb, "02_업무단계")
    stage_who = {}
    for d in decs:
        for w in (d.get("who_operates") or []):
            lst = stage_who.setdefault(d.get("stage_ref", ""), [])
            if w not in lst:
                lst.append(w)
    for i, sname in enumerate(stages):
        r = 2 + i
        sid = "SC%02d" % (i + 1)
        _put(ws, r, r"^단계ID", sid); _put(ws, r, r"^단계명", sname)
        if i > 0:
            _put(ws, r, r"선행 단계ID", sc_ref("SC%02d" % i))
        if stage_who.get(sid):
            _put(ws, r, r"참여자ID", ", ".join(st_ref(w) for w in stage_who[sid][:6]))
        if fr and cd.get("stage_ref") == sid and cd.get("trigger"):
            _put(ws, r, r"트리거", cd.get("trigger", ""))
        set_prov(ws, r, PROV); set_conf(ws, r, CONF)
        set_status(ws, r, "Aim시드·단계미분해(인터뷰 분해要)" if (unsplit and len(stages) == 1) else "Aim시드")

    # ═══ 03_용어집 ← 등재된 용어 (SoT 열은 (Tech확인) — 비워 둠) ═══
    #    객체 행은 식별 단위(grain) 시드 — Build 초벌 제안, 현업이 인터뷰에서 확정. Tech Grain과 대조됨.
    GR = {_nrm(o.get("name", "")): str(o.get("grain", "") or "") for o in (core.get("objects") or [])}
    ws = _sheet(wb, "03_용어집")
    for i, (nm, typ, dfn, anc, note, stt) in enumerate(terms):
        r = 2 + i
        _put(ws, r, r"^용어ID", TMM.get(_nrm(nm), "")); _put(ws, r, r"용어\(국문\)", nm)
        _put(ws, r, r"^유형", typ)
        if typ == "객체" and GR.get(_nrm(nm)):
            _put(ws, r, r"식별 단위|1건", GR.get(_nrm(nm)))
        if anc:
            _put(ws, r, r"앵커", "Y")
        if dfn:
            _put(ws, r, r"^정의", dfn)
        if note:
            _put(ws, r, r"^비고", note)
        set_prov(ws, r, PROV); set_conf(ws, r, "추론"); set_status(ws, r, stt)

    # ═══ 06_의사결정 ← decisions — 발생 단계ID='SCnn · 발동조건' 라운드트립 계약 유지 ═══
    ws = _sheet(wb, "06_의사결정")
    for i, d in enumerate(decs):
        r = 2 + i
        is_core = bool(fr) and d.get("name") == cd.get("name")
        _put(ws, r, r"의사결정ID", dc_id(d.get("name", ""))); _put(ws, r, r"의사결정명", d.get("name", ""))
        ref, trig = d.get("stage_ref", "") or "", str(d.get("trigger", "") or "").replace(",", " ")
        _put(ws, r, r"발생 단계ID", (ref + " · " + trig) if (ref and trig) else (ref or trig))
        _put(ws, r, r"^층위", d.get("level", "operational"))
        if d.get("who_operates"):
            _put(ws, r, r"참여자ID", ", ".join(st_ref(w) for w in d.get("who_operates")[:6]))
        if d.get("who_approves"):
            _put(ws, r, r"승인자ID", st_ref(d.get("who_approves")))
        if is_core:
            inputs = cd.get("inputs_needed") or [dd for mm in (fr.get("driver_map") or [])
                                                 if mm.get("decision") == d.get("name") for dd in (mm.get("drivers") or [])]
            if inputs:
                _put(ws, r, r"필요 입력", ", ".join(tm_ref(x) for x in inputs[:8]))
        mk = [mm for mm in (fr.get("driver_map") or []) if mm.get("decision") == d.get("name")]
        if mk and mk[0].get("kpis"):
            _put(ws, r, r"참조 지표", ", ".join(kp_ref(x) for x in mk[0]["kpis"][:5]))  # (2차) 역채움
        set_prov(ws, r, PROV); set_conf(ws, r, CONF)
        set_status(ws, r, "Frame반영" if is_core else "Aim시드")
    # exec_decision이 별도 행으로 없으면 추가
    if fr and ex.get("name") and not any(_nrm(d.get("name", "")) == _nrm(ex.get("name")) for d in decs):
        r = 2 + len(decs)
        _put(ws, r, r"의사결정ID", dc_id(ex.get("name", ""))); _put(ws, r, r"의사결정명", ex.get("name", ""))
        _put(ws, r, r"^층위", "executive")
        if appr:
            _put(ws, r, r"승인자ID", st_ref(appr))
        set_prov(ws, r, PROV); set_conf(ws, r, CONF); set_status(ws, r, "Frame반영")

    # ═══ 07_BQ ← rough/flagship BQ ═══
    ws = _sheet(wb, "07_BQ")
    bq = fr.get("flagship_bq") or fl.get("bq") or m.get("bq", "")
    _put(ws, 2, r"^질문ID", "CQ01"); _put(ws, 2, r"자연어 질문", bq)
    core_nm = cd.get("name") or (decs[0].get("name") if decs else "")
    if core_nm:
        _put(ws, 2, r"대상 의사결정ID", dc_ref(core_nm))
    if cd.get("stage_ref"):
        _put(ws, 2, r"관련 단계ID", sc_ref(cd.get("stage_ref")))
    if kpis:
        _put(ws, 2, r"필요 KPI", ", ".join(kp_ref(k.get("name", "")) for k in kpis[:3]))  # (2차) 역채움
    req = fl.get("bq_required") or {}
    need_terms = ([fr.get("anchor_object")] if fr.get("anchor_object") else []) + (req.get("objects") or [])
    if need_terms:
        _put(ws, 2, r"필요 용어ID", ", ".join(tm_ref(x) for x in need_terms[:6]))
    set_prov(ws, 2, PROV); set_conf(ws, 2, CONF)
    set_status(ws, 2, "Frame반영" if fr.get("flagship_bq") else "Aim시드")

    # ═══ 08_KPI ← flagship.kpis — 도메인 경계 표기 ═══
    ws = _sheet(wb, "08_KPI")
    for i, k in enumerate(kpis):
        r = 2 + i
        formula = k.get("formula", "")
        if k.get("formula_boilerplate") and k.get("definition"):
            formula = k.get("definition", "")  # 보일러플레이트 산식이면 정의문이 더 유용
        _put(ws, r, r"^KPI_ID", KPM.get(_nrm(k.get("name", "")), "")); _put(ws, r, r"^KPI명", k.get("name", ""))
        _put(ws, r, r"정의/산식|산식", formula); _put(ws, r, r"^단위", k.get("unit", ""))
        dims = k.get("dimensions") or []
        if dims:
            _put(ws, r, r"차원 용어", ", ".join(tm_ref(x) for x in dims[:6]))
        _put(ws, r, r"^도메인", "이번 도메인")
        set_prov(ws, r, PROV); set_conf(ws, r, "추론"); set_status(ws, r, "Aim시드")

    # ═══ 09_KPI인과 ← run.kpi_causal ═══
    ws = _sheet(wb, "09_KPI인과")
    for i, e in enumerate((run.get("kpi_causal") or [])[:30]):
        g = lambda *ks: next((e[k] for k in ks if e.get(k) not in (None, "")), "")
        r = 2 + i
        _put(ws, r, r"^인과ID", "KC%02d" % (i + 1))
        _put(ws, r, r"원인 KPI", kp_ref(g("cause_kpi", "cause")))
        _put(ws, r, r"영향 KPI", kp_ref(g("effect_kpi", "effect")))
        _put(ws, r, r"관계 유형", g("relation", "rel", "rel_type")); _put(ws, r, r"^방향", g("direction", "dir"))
        _put(ws, r, r"^강도", g("strength"))
        sd = g("shared_dimension", "shared_dim", "dimension")
        if sd:
            _put(ws, r, r"공유 차원", ", ".join(tm_ref(x.strip()) for x in str(sd).split(",") if x.strip()))
        _put(ws, r, r"검증 로직", g("verify_logic", "verify", "logic")); _put(ws, r, r"필요 데이터", g("needed_data", "data"))
        set_prov(ws, r, "client_adopted"); set_conf(ws, r, "문서기반"); set_status(ws, r, "Aim시드")

    # ═══ 10_객체관계 ← core.links — 카디널리티·근거는 Tech D 실측 지면(빈 칸) ═══
    ws = _sheet(wb, "10_객체관계")
    for i, l in enumerate((core.get("links") or [])[:20]):
        r = 2 + i
        _put(ws, r, r"^관계ID", "RL%02d" % (i + 1))
        _put(ws, r, r"원 객체", tm_ref(l.get("from", ""))); _put(ws, r, r"관계명", l.get("name", ""))
        _put(ws, r, r"대상 객체", tm_ref(l.get("to", "")))
        set_prov(ws, r, "standard_generated"); set_conf(ws, r, "추론"); set_status(ws, r, "Build반영")

    # ═══ 11_상태생애주기 ← frame.anchor_lifecycle — 데이터 흔적은 (Tech확인) ═══
    ws = _sheet(wb, "11_상태생애주기")
    for i, stt in enumerate((fr.get("anchor_lifecycle") or [])[:12]):
        r = 2 + i
        _put(ws, r, r"^상태ID", "LC%02d" % (i + 1))
        _put(ws, r, r"대상 객체", tm_ref(fr.get("anchor_object", ""))); _put(ws, r, r"^상태명", stt)
        _put(ws, r, r"^순서", str(i + 1))
        set_prov(ws, r, "standard_generated"); set_conf(ws, r, "추론"); set_status(ws, r, "Frame반영")

    # ═══ 12_Action ← core.actions — 기록 시스템은 (Tech확인) ═══
    ws = _sheet(wb, "12_Action")
    acts = (core.get("actions") or [])[:15]
    ACM = {_nrm(a.get("name", "")): "AC%02d" % (i + 1) for i, a in enumerate(acts)}
    def ac_ref(nm):
        return _bi(ACM.get(_nrm(nm), ""), nm)
    for i, a in enumerate(acts):
        r = 2 + i
        _put(ws, r, r"^ActionID", "AC%02d" % (i + 1)); _put(ws, r, r"^Action명", a.get("name", ""))
        if a.get("decision_ref"):
            _put(ws, r, r"발동 의사결정", dc_ref(a.get("decision_ref")))
        if a.get("on_object"):
            _put(ws, r, r"대상 객체", tm_ref(a.get("on_object")))
        set_prov(ws, r, "standard_generated"); set_conf(ws, r, "추론"); set_status(ws, r, "Build반영")

    # ═══ 13_규칙 ← core.rules — LLM 추출 + exec_decision 결정적 폴백(결정의 존재=기준의 증거) ═══
    rules = [ru for ru in (core.get("rules") or []) if isinstance(ru, dict) and (ru.get("description") or ru.get("name"))][:10]
    llm_rules = bool(rules)
    if not rules and fr and ex.get("name"):
        rules = [{"kind": "임계 기준", "description": ex.get("name", "") + " 판정 기준",
                  "decision_ref": ex.get("name", ""),
                  "action_ref": next((a.get("name", "") for a in acts if _nrm(a.get("decision_ref", "")) == _nrm(ex.get("name"))), ""),
                  "threshold": "미확인 — 인터뷰", "logic": "", "owner": appr,
                  "note": "exec 결정 존재 자체가 기준의 증거 — 기준값 인터뷰 확보要"}]
    BRM = {_nrm(ru.get("description") or ru.get("name") or ""): "BR%02d" % (i + 1) for i, ru in enumerate(rules)}
    ws = _sheet(wb, "13_규칙")
    for i, ru in enumerate(rules):
        r = 2 + i
        _put(ws, r, r"^규칙ID", "BR%02d" % (i + 1))
        _put(ws, r, r"규칙 종류", ru.get("kind", ""))
        _put(ws, r, r"^설명", ru.get("description", "") or ru.get("name", ""))
        if ru.get("applies_to"):
            _put(ws, r, r"적용 용어", ", ".join(tm_ref(x.strip()) for x in str(ru["applies_to"]).split(",") if x.strip()))
        if ru.get("decision_ref"):
            _put(ws, r, r"발동 의사결정", dc_ref(ru.get("decision_ref")))
        if ru.get("action_ref"):
            _put(ws, r, r"연계 Action", ac_ref(ru.get("action_ref")))
        _put(ws, r, r"^기준값", ru.get("threshold", ""))
        _put(ws, r, r"로직", ru.get("logic", ""))
        if ru.get("owner"):
            _put(ws, r, r"오너ID", st_ref(ru.get("owner")))
        if ru.get("note"):
            _put(ws, r, r"^비고", ru.get("note"))
        set_prov(ws, r, "standard_generated"); set_conf(ws, r, "추론")
        set_status(ws, r, "Build반영" if llm_rules else "Frame반영")
    # 12 역채움 — 발동 규칙ID(2차): 규칙이 로직의 주인, Action 쪽은 도구가 되쓴다
    wsa = _sheet(wb, "12_Action")
    for i, ru in enumerate(rules):
        aref = ru.get("action_ref") or ""
        if not aref:
            continue
        for j, a in enumerate(acts):
            if _nrm(a.get("name", "")) == _nrm(aref):
                _put(wsa, 2 + j, r"발동 규칙ID", "BR%02d" % (i + 1))

    # ═══ 14_예외 ← core.exceptions — 단계·상태·규칙은 이름→ID 해소(병기) ═══
    SCBYNAME = {_nrm(s): "SC%02d" % (i + 1) for i, s in enumerate(stages)}
    LCBYNAME = {_nrm(s): "LC%02d" % (i + 1) for i, s in enumerate((fr.get("anchor_lifecycle") or [])[:12])}
    ws = _sheet(wb, "14_예외")
    for i, ecx in enumerate([e2 for e2 in (core.get("exceptions") or []) if isinstance(e2, dict) and e2.get("description")][:10]):
        r = 2 + i
        _put(ws, r, r"^예외ID", "EX%02d" % (i + 1))
        _put(ws, r, r"^설명", ecx.get("description", ""))
        stg = str(ecx.get("stage", "") or "")
        if stg:
            sid = SCBYNAME.get(_nrm(stg), "")
            _put(ws, r, r"발생 단계ID", _bi(sid, stg) if sid else stg)
        stv = str(ecx.get("state", "") or "")
        if stv:
            lid = LCBYNAME.get(_nrm(stv), "")
            _put(ws, r, r"관련 상태ID", _bi(lid, stv) if lid else stv)
        _put(ws, r, r"발생 조건", ecx.get("condition", ""))
        _put(ws, r, r"기대 동작", ecx.get("expected", ""))
        _put(ws, r, r"미처리 시 영향", ecx.get("impact", ""))
        rr = ecx.get("rule_ref") or ""
        if rr:
            bid = BRM.get(_nrm(rr), "")
            _put(ws, r, r"연결 규칙ID", bid or str(rr)[:30])
        set_prov(ws, r, "standard_generated"); set_conf(ws, r, "추론"); set_status(ws, r, "Build반영")

    # ═══ 15_성공기준 ← stop_condition (검증게이트) ═══
    ws = _sheet(wb, "15_성공기준")
    _put(ws, 2, r"^기준ID", "CR01"); _put(ws, 2, r"기준 유형", "검증게이트")
    _put(ws, 2, r"^설명", "BQ 1개 실데이터 관통")
    if kpis:
        _put(ws, 2, r"측정 KPI", ", ".join(kp_ref(k.get("name", "")) for k in kpis[:3]))
    _put(ws, 2, r"검증 질문", "CQ01")
    if fr.get("stop_condition"):
        _put(ws, 2, r"목표값", fr.get("stop_condition", ""))
    set_prov(ws, 2, PROV); set_conf(ws, 2, "문서기반" if fr.get("stop_condition") else "추론")
    set_status(ws, 2, "Frame반영" if fr else "Aim시드")

    # ═══ 99_인터뷰기록 ← run.capture_log — 검증본 재업로드 diff 자동 추기 ═══
    ws = _sheet(wb, "99_인터뷰기록")
    if ws is not None:
        for i, L in enumerate((run.get("capture_log") or [])[:50]):
            if not isinstance(L, dict):
                continue
            r = 2 + i
            _put(ws, r, r"^기록ID", "IL%02d" % (i + 1))
            _put(ws, r, r"^일자", str(L.get("d", ""))[:10])
            _put(ws, r, r"다룬 시트", str(L.get("sheets", "") or "재업로드"))
            _put(ws, r, r"핵심 인사이트", str(L.get("note", "") or "검증본 재업로드 반영"))
            _put(ws, r, r"갱신된 ID", ", ".join((L.get("ids") or [])[:30]))

    # ═══ 참조 열 드롭다운(제안형) — 병기 목록을 숨김 시트 99_참조목록에서 공급 ═══
    #    다중 참조·'SCnn · 조건' 접미가 있으므로 강제하지 않는다(showErrorMessage=False)
    lists = {
        "SC": [sc_ref("SC%02d" % (i + 1)) for i in range(len(stages))],
        "ST": [st_ref(d) for d in combo] + ([st_ref(appr)] if (fr and appr and _nrm(appr) not in [_nrm(x) for x in combo]) else []),
        "DC": [dc_ref(d.get("name", "")) for d in decs] + ([dc_ref(ex.get("name"))] if (fr and ex.get("name") and not any(_nrm(d.get("name", "")) == _nrm(ex.get("name")) for d in decs)) else []),
        "KP": [kp_ref(k.get("name", "")) for k in kpis],
        "TM": [tm_ref(t[0]) for t in terms],
        "LC": [_bi("LC%02d" % (i + 1), s) for i, s in enumerate((fr.get("anchor_lifecycle") or [])[:12])],
        "CQ": [_bi("CQ01", (bq or "")[:30])] if bq else [],
        "AC": [ac_ref(a.get("name", "")) for a in acts],
        "BR": [_bi("BR%02d" % (i + 1), (ru.get("description") or ru.get("name") or "")[:30]) for i, ru in enumerate(rules)],
    }
    if "99_참조목록" in wb.sheetnames:
        del wb["99_참조목록"]
    ref = wb.create_sheet("99_참조목록")
    ref.sheet_state = "hidden"
    kinds = ["SC", "ST", "DC", "KP", "TM", "LC", "CQ", "AC", "BR"]
    letter = {}
    for ci, kind in enumerate(kinds, 1):
        ref.cell(1, ci, kind)
        letter[kind] = ref.cell(1, ci).column_letter
        for ri, v in enumerate(lists.get(kind) or [], 2):
            ref.cell(ri, ci, v)
    def dv_ref(sheet_key, pat, kind):
        w2 = _sheet(wb, sheet_key)
        if w2 is None or not lists.get(kind):
            return
        c = _hcol(w2, pat)
        if not c:
            return
        dv = DataValidation(type="list",
                            formula1="'99_참조목록'!$%s$2:$%s$%d" % (letter[kind], letter[kind], 1 + len(lists[kind])),
                            allow_blank=True, showErrorMessage=False)
        w2.add_data_validation(dv)
        L = w2.cell(1, c).column_letter
        dv.add("%s2:%s200" % (L, L))
    for sk, pat, kind in [
        ("02_업무단계", r"선행 단계ID", "SC"), ("02_업무단계", r"참여자ID", "ST"),
        ("04_현행산출물", r"소유자ID", "ST"), ("04_현행산출물", r"관련 단계ID", "SC"),
        ("05_PainPoint", r"겪는 사람ID", "ST"), ("05_PainPoint", r"발생 단계ID", "SC"), ("05_PainPoint", r"연결 질문ID", "CQ"),
        ("06_의사결정", r"발생 단계ID", "SC"), ("06_의사결정", r"참여자ID", "ST"), ("06_의사결정", r"승인자ID", "ST"),
        ("06_의사결정", r"필요 입력", "TM"), ("06_의사결정", r"참조 지표", "KP"),
        ("07_BQ", r"질문자ID", "ST"), ("07_BQ", r"대상 의사결정ID", "DC"), ("07_BQ", r"관련 단계ID", "SC"),
        ("07_BQ", r"필요 KPI", "KP"), ("07_BQ", r"필요 용어ID", "TM"),
        ("08_KPI", r"차원 용어", "TM"),
        ("09_KPI인과", r"원인 KPI", "KP"), ("09_KPI인과", r"영향 KPI", "KP"), ("09_KPI인과", r"공유 차원", "TM"),
        ("10_객체관계", r"원 객체", "TM"), ("10_객체관계", r"대상 객체", "TM"),
        ("11_상태생애주기", r"대상 객체", "TM"),
        ("12_Action", r"발동 의사결정", "DC"), ("12_Action", r"대상 객체", "TM"), ("12_Action", r"변경 속성", "TM"),
        ("12_Action", r"발동 규칙ID", "BR"),
        ("13_규칙", r"적용 용어", "TM"), ("13_규칙", r"발동 의사결정", "DC"), ("13_규칙", r"연계 Action", "AC"), ("13_규칙", r"오너ID", "ST"),
        ("14_예외", r"발생 단계ID", "SC"), ("14_예외", r"관련 상태ID", "LC"), ("14_예외", r"연결 규칙ID", "BR"),
        ("15_성공기준", r"측정 KPI", "KP"), ("15_성공기준", r"검증 질문", "CQ"), ("15_성공기준", r"담당자ID", "ST"),
    ]:
        dv_ref(sk, pat, kind)

    # ── 옵션 시트 제외(주석처리 개념) — 산출본에서만 빼고 템플릿은 그대로. 되살리려면 아래 목록에서 지우면 된다.
    #    04·05: 파이프라인 미소비(인터뷰 수집 지면) · 09: 인과 데이터가 있으면 유지("있으면 반드시" 계약)
    _OPT_HIDE = ["04_현행산출물", "05_PainPoint"] + ([] if run.get("kpi_causal") else ["09_KPI인과"])
    for _nm in _OPT_HIDE:
        _w = _sheet(wb, _nm)
        if _w is not None and _w.title in wb.sheetnames and len(wb.sheetnames) > 1:
            del wb[_w.title]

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
        # tech_seed(LLM 분배 추론 — 브라우저 생성·린트 후 run에 동봉)가 있으면 분과별로 상이하게,
        # 없으면 결정적 폴백 — 단 "모르면 빈칸" 원칙: 통짜 문자열 복사는 하지 않는다.
        seed = run.get("tech_seed") or {}
        dsmap = {_nrm(x.get("dept", "")): x for x in (seed.get("dept_systems") or []) if isinstance(x, dict)}
        syslist = [s for s in (fl.get("systems") or []) if str(s).strip()]
        # 구축 대상 플랫폼은 분과별 As-Is 분배에서 제외 — 화면은 분과 수만큼이 아니라 결정 단위 하나(C 시트에서만 다룸)
        meta0 = {_nrm(m.get("name", "")): m for m in (seed.get("system_meta") or []) if isinstance(m, dict)}
        def _is_bt(s):
            m = meta0.get(_nrm(s)) or {}
            return bool(m.get("is_build_target")) or m.get("type") == "구축플랫폼" or "palantir" in str(s).lower()
        sysset = set(_nrm(s) for s in syslist if not _is_bt(s))
        depts = []
        for d in (cd.get("who_operates") or []) + (fl.get("who_combo") or []):
            if d and d not in depts:
                depts.append(d)
        # 분과별 관련 의사결정 — who_operates 매칭 (전 결정 나열 금지) + DC ID·발생 단계 병기
        decs = [d for d in (fl.get("decisions") or []) if d and d.get("name")]
        if cd.get("name") and not any(d.get("name") == cd.get("name") for d in decs):
            decs.insert(0, dict(cd))
        DCM = _reg_map(run, "DC", [d.get("name", "") for d in decs])
        def _dept_ctx(dept):
            hits = [d for d in decs if dept in (d.get("who_operates") or [])]
            if not hits:
                return "관련 의사결정: 미매핑 — 인터뷰 확인要"
            return "관련 의사결정: " + ", ".join(
                (DCM.get(_nrm(d.get("name", "")), "") + " " + d.get("name", "")).strip()
                + ("(" + d.get("stage_ref") + ")" if d.get("stage_ref") else "") for d in hits[:4])
        c_sys = _hcol(ws, r"시스템", header_row=3)      # '관련시스템' 열 (헤더는 3행)
        for i, dept in enumerate(depts or ["(현업 분과)"]):
            r = 4 + i
            setv(ws, r, 1, dept)                        # 분과명 — 각 분과 개별 행
            ds = dsmap.get(_nrm(dept))
            dsys = [s for s in ((ds or {}).get("systems") or []) if _nrm(s) in sysset]
            ctx = _dept_ctx(dept)
            if c_sys and dsys:
                setv(ws, r, c_sys, ", ".join(dsys[:4]))  # 분과별 후보(추론) — 인터뷰 확인要
                if (ds or {}).get("rationale"):
                    ctx += " · 근거: " + str(ds["rationale"])[:40]
            elif c_sys:
                ctx += " · 시스템 후보는 C 시트 참조(인터뷰 확인要)"  # 모르면 빈칸 — 통짜 복사 금지
            setv(ws, r, 12, ctx)                        # L5설명(문맥 시드, Tech가 실제 L5로 교체)
            setv(ws, r, 14, "Agent초벌·추론"); setv(ws, r, 15, "FDE작성중")
    # 시트 C: 원천 시스템별 1행 — As-Is 시스템 지형 우선, 없으면 카탈로그 systems 배열(행 분리) + tech_seed 메타
    if "C_원천·접근" in wb.sheetnames:
        ws = wb["C_원천·접근"]; clear_from(ws, 4)
        seed = run.get("tech_seed") or {}
        meta = {_nrm(m.get("name", "")): m for m in (seed.get("system_meta") or []) if isinstance(m, dict)}
        systems = []
        for a in asis:
            s0 = (a.get("system") or "").strip()
            if s0 and s0 not in systems:
                systems.append(s0)
        if not systems:
            systems = [s for s in (fl.get("systems") or []) if str(s).strip()]  # 배열 그대로 — 시스템당 1행
        c_stage = _hcol(ws, r"업무구간", header_row=3)
        c_note = _hcol(ws, r"비고", header_row=3)
        for i, s0 in enumerate(systems[:15]):
            r = 4 + i
            setv(ws, r, 1, s0)
            m = meta.get(_nrm(s0)) or {}
            low = s0.lower()
            typ = m.get("type") or ("SAP" if "sap" in low else "Legacy" if "legacy" in low
                                    else "구축플랫폼" if "palantir" in low else "")
            if typ:
                setv(ws, r, 2, typ)
            if c_stage and m.get("stages"):
                setv(ws, r, c_stage, ", ".join(list(m.get("stages") or [])[:4]))
            note = ("구축 대상 플랫폼 — 원천 아님" if (m.get("is_build_target") or typ == "구축플랫폼") else str(m.get("note", "") or ""))
            if c_note and note:
                setv(ws, r, c_note, note)
            setv(ws, r, 13, "FDE작성중")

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
    # 매핑 열 TM 병기 — Biz 정의서 v2와 같은 등재 순서(앵커→객체→속성→차원)로 레지스트리 정합
    # (Merge 파서는 병기 스트립 후 이름 조인 — 신·구 겸용)
    term_names = []
    if fr.get("anchor_object"):
        term_names.append(fr.get("anchor_object"))
    term_names += [o.get("name", "") for o in (core.get("objects") or [])[:15]]
    term_names += [p2.get("name", "") for p2 in (core.get("properties") or [])[:25]]
    for k2 in (fl.get("kpis") or [])[:15]:
        term_names += list(k2.get("dimensions") or [])
    TMM = _reg_map(run, "TM", [t for t in term_names if str(t).strip()])
    seen_gap = set()
    for i, p in enumerate(props):
        r = 4 + i
        prop = p.get("of_object", "") + "." + p.get("name", "")
        st, sc = p.get("std_table", ""), p.get("std_column", "")
        is_gap = _gap_of(prop, p.get("name", ""))
        if is_gap:
            seen_gap.add(_nrm(prop)); seen_gap.add(_nrm(p.get("name", "")))
        setv(ws, r, 2, st); setv(ws, r, 4, "SAP(추정)" if st else ""); setv(ws, r, 5, "표준" if st else ""); setv(ws, r, 7, sc)
        setv(ws, r, 22, _bi(TMM.get(_nrm(p.get("name", "")), ""), prop))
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
    # ── 옵션 시트 제외(주석처리 개념) — 산출본에서만 빼고 템플릿은 보존. 되살리려면 아래 목록에서 지우면 된다.
    #    A: As-Is 분석서가 적재된 경우만 유지(고객 자료 전사본 — 지우면 안 됨) · C: 접근 리스크 대장(기계 미소비)
    _OPT_HIDE = (["A_업무·화면매핑"] if not asis else []) + ["C_원천·접근"]
    for _nm in _OPT_HIDE:
        if _nm in wb.sheetnames and len(wb.sheetnames) > 1:
            del wb[_nm]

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
        # pk_property·backing_dataset: Merge 조인이 Tech B의 키 여부(PK) 실측에서 수확해 core에 실은 값
        E.append([kebab(o.get("name", "")), o.get("name", ""), o.get("definition", ""),
                  kebab(o.get("pk_property", "")) if o.get("pk_property") else "",
                  o.get("backing_dataset", "") or ""])
    P = wb.create_sheet("Properties"); P.append(["entity_id", "property_id", "display_name", "type", "source_ref", "backing_column", "flag"])
    for p in core.get("properties", []):
        P.append([kebab(p.get("of_object", "")), kebab(p.get("name", "")), p.get("name", ""), "string",
                  p.get("origin_ref", ""), "", "needs_review" if p.get("needs_review") else ""])
    L = wb.create_sheet("Links"); L.append(["link_id", "from_entity", "to_entity", "cardinality", "backing", "note"])
    for l in core.get("links", []):
        L.append([_link_token(l.get("name", "")), kebab(l.get("from", "")), kebab(l.get("to", "")), "MANY_TO_ONE", "", ""])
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
