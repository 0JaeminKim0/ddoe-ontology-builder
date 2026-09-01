# exporters.py — run.json → 플랫폼 중립 산출물 (결정론 변환, LLM·외부 의존성 없음)
#   to_linkml(run)  : LinkML YAML  — 피벗 스키마 (LinkML 툴체인이 JSON-LD·OWL·SQL DDL·Pydantic 생성)
#   to_dbt(run)     : dbt semantic layer YAML — semantic_models + metrics (MetricFlow)
#   to_context(run) : LLM Context Pack (markdown) — 에이전트 시스템 프롬프트용 온톨로지 번들
# 공통 원칙: 값을 지어내지 않는다. 산식이 보일러플레이트면 그대로 옮기고 TODO로 표시.
import re
import json


def _ascii_id(s, prefix, idx):
    """dbt/LinkML 식별자용 snake_case ascii. 한글 등은 label로 보존하고 id는 결정론 생성."""
    base = re.sub(r"[^a-zA-Z0-9]+", "_", str(s or "")).strip("_").lower()
    base = re.sub(r"_+", "_", base)
    if base and re.match(r"^[a-z]", base):
        return base
    return "%s_%02d%s" % (prefix, idx, ("_" + base) if base else "")


def _yq(s):
    """YAML 값 안전 인용."""
    s = str(s or "")
    if s == "":
        return '""'
    if re.search(r"[:#\[\]{}&*!|>'\"%@`,\n]", s) or s.strip() != s:
        return json.dumps(s, ensure_ascii=False)
    return s


def _core(run):
    c = run.get("core") or {}
    return (c.get("objects") or []), (c.get("properties") or []), (c.get("links") or []), (c.get("actions") or [])


def _kpis(run):
    return ((run.get("flagship") or {}).get("kpis")) or []


# ---------------------------------------------------------------- LinkML
def to_linkml(run):
    objects, props, links, actions = _core(run)
    fl = run.get("flagship") or {}
    m = run.get("meta") or {}
    ids = {}
    for i, o in enumerate(objects):
        ids[o.get("name", "")] = _ascii_id(o.get("name", ""), "class", i + 1)
    L = []
    L.append("# LinkML schema — decision-first 온톨로지 (도구 생성, 검증 전 초안)")
    L.append("# 소비: linkml-convert 로 JSON-LD context / OWL / SQL DDL / Pydantic 생성 가능")
    L.append("id: https://example.org/ontology/%s" % _ascii_id(fl.get("code", "slice"), "slice", 1))
    L.append("name: %s" % _ascii_id(fl.get("code", "slice"), "slice", 1))
    L.append("title: %s" % _yq(fl.get("name", "")))
    L.append("description: %s" % _yq("BQ: " + (m.get("bq", "") or fl.get("bq", ""))))
    L.append("prefixes:")
    L.append("  linkml: https://w3id.org/linkml/")
    L.append("default_range: string")
    L.append("")
    # enums: 생애주기
    lc_enums = [(o, o.get("lifecycle") or []) for o in objects if o.get("lifecycle")]
    if lc_enums:
        L.append("enums:")
        for o, lc in lc_enums:
            L.append("  %s_status:" % ids[o.get("name", "")])
            L.append("    description: %s" % _yq(o.get("name", "") + " 생애주기"))
            L.append("    permissible_values:")
            for v in lc:
                L.append("      %s: {}" % _yq(v))
        L.append("")
    L.append("classes:")
    for i, o in enumerate(objects):
        cid = ids[o.get("name", "")]
        L.append("  %s:" % cid)
        L.append("    title: %s" % _yq(o.get("name", "")))
        if o.get("definition"):
            L.append("    description: %s" % _yq(o.get("definition")))
        own = [p for p in props if p.get("of_object") == o.get("name")]
        rel = [l for l in links if l.get("from") == o.get("name")]
        if own or rel or o.get("lifecycle"):
            L.append("    attributes:")
        if o.get("lifecycle"):
            L.append("      status:")
            L.append("        range: %s_status" % cid)
        for j, p in enumerate(own):
            pid = _ascii_id(p.get("name", ""), "attr", j + 1)
            L.append("      %s:" % pid)
            L.append("        title: %s" % _yq(p.get("name", "")))
            if p.get("name") and p.get("name") == o.get("pk_property"):
                L.append("        identifier: true")
            ann = []
            if p.get("origin"):
                ann.append(("origin", p.get("origin")))
            if p.get("origin_ref"):
                ann.append(("origin_ref", p.get("origin_ref")))
            if p.get("std_table"):
                ann.append(("sap_backing", p.get("std_table", "") + "." + p.get("std_column", "")))
            if p.get("needs_review"):
                ann.append(("needs_review", "true"))
            if ann:
                L.append("        annotations:")
                for k, v in ann:
                    L.append("          %s: %s" % (k, _yq(v)))
        for k2, l in enumerate(rel):
            lid = _ascii_id(l.get("name", ""), "rel", k2 + 1)
            L.append("      %s:" % lid)
            L.append("        title: %s" % _yq(l.get("name", "")))
            L.append("        range: %s" % ids.get(l.get("to", ""), "string"))
            L.append("        annotations: {relation: link%s}" % (", needs_review: \"true\"" if l.get("needs_review") else ""))
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- dbt semantic layer
_BOILER = re.compile(r"조건을\s*만족한\s*건수|집계값\s*또는\s*평균값")


def to_dbt(run):
    objects, props, links, actions = _core(run)
    kpis = _kpis(run)
    fl = run.get("flagship") or {}
    L = []
    L.append("# dbt semantic layer (MetricFlow) — decision-first 온톨로지에서 생성 (검증 전 초안)")
    L.append("# 주의: model ref·measure expr 는 실제 웨어하우스 테이블 확정 후 채울 것 (TODO 표시)")
    L.append("semantic_models:")
    for i, o in enumerate(objects):
        oid = _ascii_id(o.get("name", ""), "entity", i + 1)
        own = [p for p in props if p.get("of_object") == o.get("name")]
        rel = [l for l in links if l.get("from") == o.get("name")]
        L.append("  - name: %s" % oid)
        L.append("    label: %s" % _yq(o.get("name", "")))
        if o.get("definition"):
            L.append("    description: %s" % _yq(o.get("definition")))
        L.append("    model: ref('%s')  # TODO: 실제 모델명" % oid)
        L.append("    entities:")
        L.append("      - name: %s_id" % oid)
        L.append("        type: primary  # TODO: PK 컬럼 확정")
        for l in rel:
            fid = _ascii_id(l.get("to", ""), "entity", 0)
            L.append("      - name: %s_id" % fid)
            L.append("        type: foreign  # link: %s" % (l.get("name", "")))
        if own or o.get("lifecycle"):
            L.append("    dimensions:")
        if o.get("lifecycle"):
            L.append("      - name: status")
            L.append("        type: categorical  # %s" % " → ".join(o.get("lifecycle") or []))
        for j, p in enumerate(own):
            pid = _ascii_id(p.get("name", ""), "dim", j + 1)
            L.append("      - name: %s" % pid)
            L.append("        label: %s" % _yq(p.get("name", "")))
            L.append("        type: categorical%s" % ("  # SAP: %s.%s" % (p.get("std_table"), p.get("std_column")) if p.get("std_table") else "  # TODO: backing 컬럼"))
    if kpis:
        L.append("")
        L.append("metrics:")
        for i, k in enumerate(kpis):
            kid = _ascii_id(k.get("name", ""), "metric", i + 1)
            f = k.get("formula", "") or ""
            boiler = bool(k.get("formula_boilerplate")) or bool(_BOILER.search(f))
            L.append("  - name: %s" % kid)
            L.append("    label: %s" % _yq(k.get("name", "")))
            L.append("    description: %s" % _yq(("산식: " + f) if f else "산식 미정의"))
            L.append("    type: simple")
            L.append("    type_params:")
            L.append("      measure: %s_measure  # TODO: %s" % (kid, "산식이 보일러플레이트 — 변수 정의 필요" if boiler else "measure 정의 필요"))
            dims = k.get("dimensions") or []
            if dims:
                L.append("    meta: {dimensions: %s, unit: %s, cycle: %s}" % (
                    json.dumps(dims, ensure_ascii=False), _yq(k.get("unit", "")), _yq(k.get("cycle", ""))))
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- LLM Context Pack
def to_context(run):
    objects, props, links, actions = _core(run)
    kpis = _kpis(run)
    fl = run.get("flagship") or {}
    fr = run.get("frame") or {}
    m = run.get("meta") or {}
    cd = fr.get("core_decision") or {}
    ledger = run.get("ledger") or {}
    causal = run.get("kpi_causal") or []
    L = []
    L.append("# 온톨로지 컨텍스트 팩 — %s (%s)" % (fl.get("name", ""), fl.get("code", "")))
    L.append("")
    L.append("> 에이전트 시스템 프롬프트용 번들. 이 문서에 없는 객체·속성·수치를 지어내지 마라.")
    L.append("> 산업: %s · 생성: %s" % (m.get("industry", ""), m.get("exported", "")))
    L.append("")
    L.append("## 이 온톨로지가 답하는 질문 (Business Question)")
    L.append(m.get("bq", "") or fl.get("bq", ""))
    if fr.get("stop_condition"):
        L.append("")
        L.append("완료 기준(정지조건): " + fr.get("stop_condition", ""))
    L.append("")
    L.append("## 추적 대상 (앵커)")
    L.append("- **%s** — 상태 흐름: %s" % (fr.get("anchor_object", ""), " → ".join(fr.get("anchor_lifecycle") or [])))
    L.append("")
    stages = [s for s in (fl.get("flow_stages") or []) if str(s).strip()]
    if len(stages) >= 2:
        L.append("## 업무 흐름 단계 (트리거 시나리오)")
        for i, s in enumerate(stages):
            L.append("%d. [SC%02d] %s" % (i + 1, i + 1, s))
        L.append("")
    L.append("## 의사결정 카탈로그")
    decs = list(fl.get("decisions") or [])
    if cd.get("name") and not any(d.get("name") == cd.get("name") for d in decs):
        decs.insert(0, dict(cd, level="operational"))
    for d in decs:
        who = " + ".join(d.get("who_operates") or []) or d.get("who_approves", "")
        L.append("- **%s** [%s] — 실행: %s%s%s" % (d.get("name", ""), d.get("level", "operational"), who,
                 (" · 발동 단계: " + d.get("stage_ref", "")) if d.get("stage_ref") else "",
                 (" · 트리거: " + d.get("trigger", "")) if d.get("trigger") else ""))
        if d.get("name") == cd.get("name") and cd.get("inputs_needed"):
            L.append("  - 필요 입력: " + ", ".join(cd.get("inputs_needed") or []))
    L.append("")
    L.append("## KPI 카탈로그")
    L.append("| KPI | 산식 | 단위 | 분석 차원 | 비고 |")
    L.append("|---|---|---|---|---|")
    for k in kpis:
        note = "산식 보일러플레이트 — 검증 필요" if k.get("formula_boilerplate") else (k.get("verdict", "") or "")
        L.append("| %s | %s | %s | %s | %s |" % (k.get("name", ""), k.get("formula", ""), k.get("unit", ""),
                 ", ".join(k.get("dimensions") or []), note))
    if causal:
        L.append("")
        L.append("## KPI 인과 관계")
        for e in causal:
            L.append("- %s → %s (%s, %s%s)%s" % (e.get("cause_kpi", ""), e.get("effect_kpi", ""),
                     e.get("relation", "") or "인과", e.get("direction", ""),
                     (" · " + e.get("strength", "")) if e.get("strength") else "",
                     (" — 공유 차원: " + e.get("shared_dimension", "")) if e.get("shared_dimension") else ""))
    L.append("")
    L.append("## 객체·속성 (이 목록이 전부다 — 목록 밖 속성을 참조하지 마라)")
    for o in objects:
        L.append("### %s" % o.get("name", ""))
        if o.get("definition"):
            L.append(o.get("definition", ""))
        if o.get("lifecycle"):
            L.append("- 상태: " + " → ".join(o.get("lifecycle") or []))
        for p in [p for p in props if p.get("of_object") == o.get("name")]:
            back = (" — SAP %s.%s" % (p.get("std_table"), p.get("std_column"))) if p.get("std_table") else " — 백킹 미확정"
            rev = " ⚑검증전" if p.get("needs_review") else ""
            L.append("- `%s`%s%s" % (p.get("name", ""), back, rev))
    if links:
        L.append("")
        L.append("## 관계 (링크)")
        for l in links:
            L.append("- %s: %s → %s%s" % (l.get("name", ""), l.get("from", ""), l.get("to", ""),
                     " ⚑검증전" if l.get("needs_review") else ""))
    if actions:
        L.append("")
        L.append("## 액션 (상태를 바꾸는 조작)")
        for a in actions:
            L.append("- %s (대상: %s%s)" % (a.get("name", ""), a.get("on_object", ""),
                     (" · 의사결정: " + a.get("decision_ref", "")) if a.get("decision_ref") else ""))
    # 제외 합의 = 에이전트 할루시네이션 가드
    excluded = [v.get("el", "") for v in ledger.values() if isinstance(v, dict) and v.get("resolution") == "속성 제외"]
    if excluded:
        L.append("")
        L.append("## 존재하지 않는 것 (공동 리뷰에서 제외 확정 — 절대 참조 금지)")
        for e in excluded:
            L.append("- %s" % e)
    return "\n".join(L) + "\n"


EXPORTS = {
    "linkml":  (to_linkml,  "ontology_linkml.yaml",      "text/yaml; charset=utf-8"),
    "dbt":     (to_dbt,     "ontology_dbt_semantic.yml", "text/yaml; charset=utf-8"),
    "context": (to_context, "ontology_context_pack.md",  "text/markdown; charset=utf-8"),
}
