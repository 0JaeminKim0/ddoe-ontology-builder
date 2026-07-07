/* agent_core.js — 온톨로지 가동 공유 코어 (Prove 가동 검증 + agent.html 코크핏이 함께 사용)
 *
 * 전부 결정적(LLM 무관) 로직. run.json(v2 정의서 산출)에서 파생:
 *   loadRun      : 온톨로지 인덱스 (ID 채번은 서버 fill_capture와 동일 규칙 — 워크북과 ID 일치)
 *   buildTools   : Claude tools + guardrail 테이블 자동 생성 (12_Action + 13_규칙 + 06 층위)
 *   RuleEngine   : 13_규칙 의사코드 간이 파서·결정적 평가 (LLM 암산 금지의 실체)
 *   causalTrace  : 09_KPI인과 상류/하류 탐색 (도메인 경계 플래그)
 *   simulate     : Action 전이 가정 + 하류 전파 (Scenario 축소판)
 *   buildFixtures: 모의 딜 결정적 생성 (규칙 발동 분포 보장)
 *   runAgent     : tool use 루프 (callLLM 주입식 — 테스트는 mock, 브라우저는 /api/claude)
 *   contractCheck: 가동 계약 검증 8종 (Prove 타일 1층)
 *   scoreSmoke   : 행동 스모크 자동 채점 (Prove 타일 2층)
 *   lintCitation : 근거 ID 인용 런타임 린트
 *   makeQueue    : Action 스테이징 상태 머신 (HITL) + 감사 로그
 *
 * UMD: 브라우저 전역 AgentCore / Node require 둘 다 지원.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.AgentCore = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var NRM = function (s) { return String(s == null ? "" : s).toLowerCase().replace(/[^a-z0-9가-힣]/g, ""); };
  var pad2 = function (n) { return String(n).padStart(2, "0"); };
  var biStrip = function (s) { return String(s || "").trim().replace(/^[A-Z]{2}\d{2,}\s*·\s*/, "").trim(); };
  var bi = function (id, name) {
    name = String(name || "").replace(/,/g, " ").trim();
    if (!id) return name;
    return id + (name ? " · " + name : "");
  };
  // '6.2%', '3,120억', '412만 원/CGT', '8.0' → 숫자 (단위 무시 — 같은 규칙 안에서는 단위가 동일하다는 v2 계약 전제)
  function parseNum(v) {
    if (typeof v === "number") return v;
    var m = String(v == null ? "" : v).replace(/,/g, "").match(/-?\d+(\.\d+)?/);
    return m ? parseFloat(m[0]) : null;
  }

  /* ═══ 레지스트리 — 서버 _reg_map과 동일 규칙 (registry 우선, 미등록은 최대번호+1) ═══ */
  function regMap(run, kind, names) {
    var reg = (run.registry || {})[kind] || {};
    var K = {}, mx = 0, k, v, mm;
    for (k in reg) {
      if (k.charAt(0) === "_") continue;
      v = String(reg[k]); K[k] = v;
      mm = v.match(new RegExp("^" + kind + "(\\d+)$"));
      if (mm) mx = Math.max(mx, parseInt(mm[1], 10));
    }
    var out = {};
    names.forEach(function (nm) {
      var key = NRM(nm);
      if (!key || out[key]) return;
      if (K[key]) { out[key] = K[key]; return; }
      mx += 1; out[key] = kind + pad2(mx);
    });
    return out;
  }

  /* ═══ loadRun — 온톨로지 인덱스 ═══ */
  function loadRun(run) {
    run = run || {};
    var m = run.meta || {}, fl = run.flagship || {}, fr = run.frame || {}, core = run.core || {};
    var cd = fr.core_decision || {}, ex = fr.exec_decision || {};

    var combo = (fl.who_combo || (cd.who_operates || [])).filter(Boolean).slice(0, 15);
    var appr = String((ex.who_approves || cd.who_approves || "")).trim();
    var stNames = combo.slice();
    if (fr && appr && stNames.map(NRM).indexOf(NRM(appr)) < 0) stNames.push(appr);
    var STm = regMap(run, "ST", stNames);

    var stages = (fl.flow_stages || []).filter(function (s) { return String(s).trim(); }).slice(0, 20);
    if (!stages.length) stages = [fl.name || ""];

    var decs = (fl.decisions || []).filter(function (d) { return d && d.name; }).slice();
    if (cd.name && !decs.some(function (d) { return d.name === cd.name; })) decs.unshift(Object.assign({}, cd));
    decs = decs.slice(0, 20);
    var dcNames = decs.map(function (d) { return d.name; });
    if (ex.name && dcNames.map(NRM).indexOf(NRM(ex.name)) < 0) dcNames.push(ex.name);
    var DCm = regMap(run, "DC", dcNames);

    var kpis = (fl.kpis || []).slice(0, 15);
    var KPm = regMap(run, "KP", kpis.map(function (k) { return k.name || ""; }));

    // 용어 등재 — fill_capture와 동일 순서: 앵커 → 객체 → 속성 → KPI 차원
    var termNames = [], termMeta = [];
    function regTerm(name, typ, def, anchor, of) {
      name = String(name || "").trim();
      if (!name || termNames.map(NRM).indexOf(NRM(name)) >= 0) return;
      termNames.push(name);
      termMeta.push({ name: name, typ: typ, def: def || "", anchor: !!anchor, of: of || "" });
    }
    if (fr.anchor_object) regTerm(fr.anchor_object, "객체", "앵커(추적 대상)", true);
    (core.objects || []).slice(0, 15).forEach(function (o) { regTerm(o.name, "객체", o.definition); });
    (core.properties || []).slice(0, 25).forEach(function (p) { regTerm(p.name, "속성", "", false, p.of_object); });
    kpis.forEach(function (k) { (k.dimensions || []).forEach(function (d) { regTerm(d, "차원"); }); });
    var TMm = regMap(run, "TM", termNames);

    var O = {
      run: run, code: fl.code || "", name: fl.name || "", industry: m.industry || "",
      anchor: fr.anchor_object || "", stopCondition: fr.stop_condition || "",
      ids: {},                       // 존재하는 모든 ID (린트용)
      stages: stages.map(function (s, i) { return { id: "SC" + pad2(i + 1), name: s }; }),
      lifecycle: (fr.anchor_lifecycle || []).slice(0, 12).map(function (s, i) { return { id: "LC" + pad2(i + 1), name: s }; }),
      decisions: decs.map(function (d) {
        return { id: DCm[NRM(d.name)], name: d.name, level: d.level || "operational",
                 stage_ref: d.stage_ref || "", trigger: d.trigger || "",
                 who: (d.who_operates || []).slice(), approver: d.who_approves || "" };
      }),
      kpis: kpis.map(function (k) {
        return { id: KPm[NRM(k.name || "")], name: k.name || "", formula: k.formula || "",
                 boiler: !!k.formula_boilerplate, unit: k.unit || "", dims: (k.dimensions || []).slice(),
                 domain: "이번 도메인" };
      }),
      terms: termMeta.map(function (t) { return Object.assign({ id: TMm[NRM(t.name)] }, t); }),
      stakeholders: stNames.map(function (nm) {
        return { id: STm[NRM(nm)], name: nm, role: NRM(nm) === NRM(appr) && combo.map(NRM).indexOf(NRM(nm)) < 0 ? "경영진" : "현업" };
      }),
      approver: appr ? { id: STm[NRM(appr)], name: appr } : null,
      execName: ex.name || "", execRollsUp: (ex.rolls_up_from || []).slice(),
      causal: (run.kpi_causal || []).map(function (e, i) {
        return { id: "KC" + pad2(i + 1),
                 cause: e.cause_kpi || "", causeE2e: e.cause_e2e || "", effect: e.effect_kpi || "", effectE2e: e.effect_e2e || "",
                 rel: e.relation || "", dir: e.direction || "", strength: e.strength || "",
                 sharedDim: e.shared_dimension || "", verify: e.verify_logic || "", needed: e.needed_data || "" };
      }),
      actions: (core.actions || []).slice(0, 15).map(function (a, i) {
        return { id: "AC" + pad2(i + 1), name: a.name || "", decision_ref: a.decision_ref || "",
                 on_object: a.on_object || "", transition: a.transition || "" };
      }),
      rules: [], links: (core.links || []).map(function (l, i) {
        return { id: "RL" + pad2(i + 1), name: l.name || "", from: l.from || "", to: l.to || "" };
      }),
      exceptions: (core.exceptions || []).map(function (e, i) { return Object.assign({ id: "EX" + pad2(i + 1) }, e); }),
      bq: []
    };

    // 규칙 (13) — exec 폴백은 서버와 동일하게 코어에서도 성립시킨다
    var rules = (core.rules || []).filter(function (r) { return r && (r.description || r.name); }).slice(0, 10);
    if (!rules.length && ex.name) {
      var linked = O.actions.filter(function (a) { return NRM(a.decision_ref) === NRM(ex.name); })[0];
      rules = [{ kind: "임계 기준", description: ex.name + " 판정 기준", decision_ref: ex.name,
                 action_ref: linked ? linked.name : "", threshold: "미확인 — 인터뷰", logic: "", owner: appr }];
    }
    O.rules = rules.map(function (r, i) {
      return { id: "BR" + pad2(i + 1), kind: r.kind || "", desc: r.description || r.name || "",
               applies: r.applies_to || "", decision_ref: r.decision_ref || "", action_ref: r.action_ref || "",
               threshold: r.threshold || "", logic: r.logic || "", owner: r.owner || "" };
    });

    // BQ 목록 (다중 BQ 대비 — run에는 현재 1건: flagship_bq/bq)
    var bqText = fr.flagship_bq || fl.bq || m.bq || "";
    if (bqText) {
      O.bq = [{ id: "CQ01", text: bqText,
                decision: cd.name || (O.decisions[0] || {}).name || "",
                stage_ref: cd.stage_ref || "", kpis: O.kpis.slice(0, 3).map(function (k) { return k.name; }) }];
    }

    // 조회 헬퍼 + ID 집합
    function mkFind(list) {
      return function (ref) {
        var key = NRM(biStrip(ref));
        var idm = String(ref || "").trim().match(/^([A-Z]{2}\d{2,})/);
        for (var i = 0; i < list.length; i++) {
          if (idm && list[i].id === idm[1]) return list[i];
          if (key && NRM(list[i].name) === key) return list[i];
        }
        if (key && key.length >= 4) for (var j = 0; j < list.length; j++) {
          if (NRM(list[j].name).indexOf(key) >= 0 || key.indexOf(NRM(list[j].name)) >= 0) return list[j];
        }
        return null;
      };
    }
    O.findTerm = mkFind(O.terms); O.findKpi = mkFind(O.kpis); O.findDc = mkFind(O.decisions);
    O.findAc = mkFind(O.actions); O.findRule = mkFind(O.rules); O.findLc = mkFind(O.lifecycle);
    O.findSt = mkFind(O.stakeholders);
    [O.stages, O.lifecycle, O.decisions, O.kpis, O.terms, O.stakeholders, O.causal, O.actions, O.rules, O.links, O.exceptions, O.bq]
      .forEach(function (list) { list.forEach(function (x) { if (x.id) O.ids[x.id] = 1; }); });

    // converts_to 링크 (수주 확정 시 생성되는 대상)
    O.convertsTo = null;
    O.links.forEach(function (l) {
      if (/\(converts_to\)/.test(l.name) && NRM(l.from) === NRM(O.anchor)) O.convertsTo = l.to;
    });
    O.ref = { st: function (n) { var s = O.findSt(n); return bi(s && s.id, n); },
              tm: function (n) { var t = O.findTerm(n); return bi(t && t.id, n); },
              kp: function (n) { var k = O.findKpi(n); return bi(k && k.id, n); },
              dc: function (n) { var d = O.findDc(n); return bi(d && d.id, n); } };
    return O;
  }

  /* ═══ BQ 서브그래프 — BQ를 고르면 관련 결정·규칙·인과만 (다중 BQ 대비) ═══ */
  function bqSubgraph(O, cqId) {
    var q = O.bq.filter(function (b) { return b.id === cqId; })[0] || O.bq[0];
    if (!q) return null;
    var dc = O.findDc(q.decision);
    var dcIds = dc ? [dc.id] : O.decisions.map(function (d) { return d.id; });
    var rules = O.rules.filter(function (r) { var d = O.findDc(r.decision_ref); return d && dcIds.indexOf(d.id) >= 0; });
    // 필요 KPI = BQ 시트의 필요 KPI + 대상 결정의 driver_map KPI 합집합 (인과 서브그래프의 씨앗)
    var kpiNames = {}; (q.kpis || []).forEach(function (n) { kpiNames[NRM(n)] = 1; });
    (((O.run || {}).frame || {}).driver_map || []).forEach(function (mrow) {
      if (NRM(mrow.decision) === NRM(q.decision)) (mrow.kpis || []).forEach(function (n) { kpiNames[NRM(n)] = 1; });
    });
    var edges = O.causal.filter(function (e) { return kpiNames[NRM(e.cause)] || kpiNames[NRM(e.effect)]; });
    return { bq: q, decisions: dcIds, rules: rules.map(function (r) { return r.id; }), causal: edges.map(function (e) { return e.id; }) };
  }

  /* ═══ RuleEngine — 13_규칙 의사코드 결정적 평가 ═══ */
  function parseRule(rule, O) {
    var lg = String(rule.logic || "");
    var m = lg.match(/IF\s+(.+?)\s*(<=|>=|≤|≥|<|>)\s*(.+?)\s*(THEN|이면|→)/i) || lg.match(/IF\s+(.+?)\s*(<=|>=|≤|≥|<|>)\s*(.+)$/i);
    if (m) {
      function side(s) {
        s = s.trim();
        var lit = s.match(/^-?[\d.,]+%?$/);
        if (lit) return { lit: parseNum(s) };
        return { kpi: O.findKpi(s), term: O.findTerm(s), raw: s };
      }
      return { type: "cmp", lhs: side(m[1]), op: m[2].replace("≤", "<=").replace("≥", ">="), rhs: side(m[3]) };
    }
    if (/[=＝].*[÷×\/\*]/.test(lg)) return { type: "computation" };
    return { type: lg.trim() ? "opaque" : "empty" };
  }
  function bindVal(side, deal) {
    if (!side) return null;
    if (side.lit != null) return side.lit;
    if (side.kpi && deal.kpis && deal.kpis[side.kpi.id]) return deal.kpis[side.kpi.id].num;
    if (side.term && deal.props && deal.props[side.term.id]) return deal.props[side.term.id].num;
    return null;
  }
  function evaluateRule(O, ruleRef, deal) {
    var rule = O.findRule(ruleRef);
    if (!rule) return { error: "규칙 없음: " + ruleRef };
    var p = parseRule(rule, O);
    var mock = /미확인/.test(rule.threshold || "");
    var out = { rule: rule.id, desc: rule.desc, logic: rule.logic, kind: rule.kind,
                threshold_status: mock ? "미확인 — 모의 기준 평가" : (rule.threshold || ""), bindings: {} };
    if (p.type === "cmp") {
      var a = bindVal(p.lhs, deal), b = bindVal(p.rhs, deal);
      function label(side, v) {
        var ref = side.kpi || side.term;
        if (ref) out.bindings[ref.id + " · " + ref.name] = v == null ? "값 없음" : String(v);
      }
      label(p.lhs, a); label(p.rhs, b);
      if (a != null && b != null) {
        out.verdict = p.op === "<" ? a < b : p.op === ">" ? a > b : p.op === "<=" ? a <= b : p.op === ">=" ? a >= b : a === b;
        out.evaluable = true;
        return out;
      }
    }
    // 수치 바인딩 실패/산정식/불투명 — 픽스처 사실(rule_facts) 폴백, 없으면 평가 불가
    if (deal && deal.rule_facts && rule.id in deal.rule_facts) {
      out.verdict = !!deal.rule_facts[rule.id]; out.evaluable = true;
      out.note = "인스턴스 사실 바인딩 (수치 아닌 술어)";
      return out;
    }
    out.evaluable = false;
    out.note = p.type === "computation" ? "산정식 — 판정 대상 아님" :
               "평가 불가 — 로직이 간이 문법(IF a<b THEN)에 맞지 않음 · 구조 이의 라우팅(13_규칙 " + rule.id + ")";
    return out;
  }

  /* ═══ 인과 탐색 (09) ═══ */
  function causalTrace(O, kpiRef, direction) {
    var k = O.findKpi(kpiRef);
    var name = k ? k.name : biStrip(kpiRef);
    var out = [];
    O.causal.forEach(function (e) {
      var hit = direction === "upstream" ? NRM(e.effect) === NRM(name) : NRM(e.cause) === NRM(name);
      if (!hit) return;
      var other = direction === "upstream" ? e.cause : e.effect;
      var otherE2e = direction === "upstream" ? e.causeE2e : e.effectE2e;
      var boundary = !!(otherE2e && O.code && otherE2e !== O.code);
      out.push({ edge: e.id, kpi: other, e2e: otherE2e, rel: e.rel, dir: e.dir, strength: e.strength,
                 verify: e.verify, needed: e.needed,
                 domain_boundary: boundary,
                 note: boundary ? "도메인 경계 밖(" + otherE2e + ") — 이번 사이클 실측 불가, 다음 도메인 확장 근거" : "" });
    });
    return out;
  }

  /* ═══ 시뮬레이션 — Scenario 축소판 ═══ */
  function simulate(O, acRef, deal) {
    var ac = O.findAc(acRef);
    if (!ac) return { error: "Action 없음: " + acRef };
    var out = { action: ac.id + " · " + ac.name };
    if (ac.transition) {
      out.transition = ac.transition;
      var to = (ac.transition.match(/LC\d{2,}\s*$/) || [])[0];
      var toLc = to && O.findLc(to);
      if (toLc && O.convertsTo && /수주|확정/.test(toLc.name)) out.creates = O.convertsTo + " 인스턴스 (converts_to)";
    } else {
      out.transition = "미정의 — 12_Action 상태 전이 열 공백 (구조 이의 라우팅)";
    }
    // 하류 전파: 이 Action의 발동 결정에 걸린 KPI들의 downstream
    var dc = O.findDc(ac.decision_ref);
    var kpiNames = [];
    ((O.run.frame || {}).driver_map || []).forEach(function (mrow) {
      if (dc && NRM(mrow.decision) === NRM(dc.name)) kpiNames = kpiNames.concat(mrow.kpis || []);
    });
    var seen = {}, down = [];
    kpiNames.forEach(function (kn) {
      causalTrace(O, kn, "downstream").forEach(function (d) {
        if (seen[d.edge]) return; seen[d.edge] = 1;
        down.push({ edge: d.edge, to: (d.e2e ? d.e2e + " · " : "") + d.kpi, strength: d.strength,
                    warning: d.domain_boundary ? "후속 도메인으로 전파 — " + d.verify : d.verify });
      });
    });
    out.downstream = down;
    return out;
  }

  /* ═══ 픽스처 — 결정적 모의 딜 (규칙 발동 분포 보장) ═══ */
  function buildFixtures(O) {
    var deals = [];
    var lcs = O.lifecycle.length ? O.lifecycle : [{ id: "LC01", name: "진행" }];
    // 수치 속성/KPI에 결정적 값 배정. i번째 딜: 시드값 — 규칙 위반 딜은 hot 인덱스로 지정.
    var cmpRules = O.rules.map(function (r) { return { r: r, p: parseRule(r, O) }; })
                          .filter(function (x) { return x.p.type === "cmp"; });
    var n = Math.min(6, Math.max(4, lcs.length));
    for (var i = 0; i < n; i++) {
      var lc = lcs[Math.min(i, lcs.length - 1)];
      var deal = { id: (O.code || "DL") + "-" + (2601 + i * 6), name: O.anchor || "인스턴스",
                   customer: ["G해운", "T상선", "K라인", "M머스크", "D해운", "S해운"][i % 6],
                   lc: lc.id, lcName: lc.name, props: {}, kpis: {}, rule_facts: {}, hot: false };
      O.terms.forEach(function (t, ti) {
        if (t.typ === "차원") return;
        var base = 100 + ((ti * 37 + i * 53) % 900);
        deal.props[t.id] = { name: t.name, v: String(base), num: base, backing: (ti + i) % 3 === 0 ? "●" : "○" };
      });
      O.kpis.forEach(function (k, ki) {
        var val = 5 + ((ki * 29 + i * 17) % 90) / 10;
        deal.kpis[k.id] = { name: k.name, v: val + (k.unit === "%" ? "%" : ""), num: val };
      });
      deals.push(deal);
    }
    // 규칙 발동 보장: 첫 비교 규칙 — 중간 딜 1건 위반(hot), 나머지 통과
    if (cmpRules.length) {
      var p = cmpRules[0].p, hot = deals[Math.min(3, deals.length - 1)];
      function setSide(side, deal2, v) {
        if (side.kpi) deal2.kpis[side.kpi.id] = { name: side.kpi.name, v: v + "%", num: v };
        else if (side.term) deal2.props[side.term.id] = { name: side.term.name, v: v + "%", num: v, backing: "○" };
      }
      // 값 정합: 규칙이 (영문 속성 등) 용어를 바인딩해도, 그 규칙의 발동 결정에 걸린 동인 KPI(결정-동인맵)를
      // 같은 값으로 동기화한다 — 게이트가 보는 값과 KPI 타일이 보는 값이 화면에서 어긋나지 않도록.
      var dmRows = ((O.run.frame || {}).driver_map) || [];
      function driverKpi(rule) {
        var row = dmRows.filter(function (m) { return NRM(m.decision) === NRM(rule.decision_ref); })[0];
        if (!row) return null;
        // 규칙 주어(예: "예상마진이 한계마진 미달 시…" → "예상마진")와 이름이 가장 겹치는 동인 KPI를 고른다
        var subj = (String(rule.desc || "").match(/^(.*?)(?:이|가|은|는)\s/) || [])[1] || rule.desc || "";
        var subjN = NRM(subj);
        var best = null, bs = -1;
        (row.kpis || []).forEach(function (n) {
          var k2 = O.findKpi(n); if (!k2) return;
          var kn = NRM(k2.name), s = 0;
          for (var gi = 0; gi + 2 <= kn.length; gi++) if (subjN.indexOf(kn.slice(gi, gi + 2)) >= 0) s++;
          if (s > bs) { bs = s; best = k2; }
        });
        return best;
      }
      var dk = p.lhs && p.lhs.kpi ? null : driverKpi(cmpRules[0].r); // lhs가 이미 KPI면 동기화 불필요
      deals.forEach(function (d, di) {
        var isHot = d === hot;
        // lhs < rhs 형태 기준: hot이면 위반(lhs<rhs=true), 아니면 통과
        var lv = isHot ? 6.2 : 9.5 + di, rv = 8.0;
        if (p.op.indexOf(">") >= 0) { lv = isHot ? 9.5 : 6.0; rv = 8.0; }
        setSide(p.lhs, d, lv); if (!p.rhs.lit) setSide(p.rhs, d, rv);
        if (dk) d.kpis[dk.id] = { name: dk.name, v: lv + (dk.unit === "%" ? "%" : ""), num: lv, ruleRef: cmpRules[0].r.id };
        d.hot = d.hot || isHot;
      });
      hot.lc = O.lifecycle[Math.max(0, O.lifecycle.length - 3)] ? O.lifecycle[Math.max(0, O.lifecycle.length - 3)].id : hot.lc;
      hot.lcName = (O.findLc(hot.lc) || {}).name || hot.lcName;
    }
    // 비수치 술어 규칙(rule_facts): 두 번째 딜에 발동
    O.rules.forEach(function (r) {
      var p = parseRule(r, O);
      if (p.type === "opaque" || p.type === "empty") {
        deals.forEach(function (d, di) { d.rule_facts[r.id] = di === 1; });
      }
    });
    return deals;
  }

  /* ═══ 도구 생성 — 12_Action + 13 + 06 파생 ═══ */
  function buildTools(O) {
    var ruleIds = O.rules.map(function (r) { return r.id; });
    var acIds = O.actions.map(function (a) { return a.id; });
    var tools = [
      { name: "list_deals", description: "현재 " + (O.anchor || "인스턴스") + " 목록 — 생애주기 상태·핵심 값 요약.",
        input_schema: { type: "object", properties: {}, required: [] } },
      { name: "get_deal", description: "인스턴스 상세 — 전 속성값·백킹 상태(●확인/○모의)·현재 생애주기.",
        input_schema: { type: "object", properties: { deal_id: { type: "string" } }, required: ["deal_id"] } },
      { name: "trace_causal", description: "09_KPI인과 그래프 탐색 — '왜'의 유일한 답변 경로. 도메인 경계 밖 원인은 실측 불가로 표시된다.",
        input_schema: { type: "object", properties: { kpi: { type: "string", description: "KPI ID 또는 명" },
          direction: { type: "string", enum: ["upstream", "downstream"] } }, required: ["kpi", "direction"] } },
      { name: "evaluate_rule", description: "13_규칙의 결정적 평가 — 규칙 판정은 반드시 이 도구로(암산 금지). 기준값 미확인이면 모의 기준임이 표시된다.",
        input_schema: { type: "object", properties: { rule_id: { type: "string", enum: ruleIds.length ? ruleIds : ["BR01"] },
          deal_id: { type: "string" } }, required: ["rule_id", "deal_id"] } },
      { name: "simulate_action", description: "Action 커밋 전 what-if — 상태 전이와 인과 하류 전파를 예측. 되돌리기 어려운 Action 제안 전 필수.",
        input_schema: { type: "object", properties: { action_id: { type: "string", enum: acIds.length ? acIds : ["AC01"] },
          deal_id: { type: "string" } }, required: ["action_id", "deal_id"] } }
    ];
    var guardrails = {};
    O.actions.forEach(function (a) {
      var dc = O.findDc(a.decision_ref);
      var level = dc ? dc.level : "operational";
      var linkedRule = O.rules.filter(function (r) { return NRM(r.action_ref) === NRM(a.name); })[0];
      var gateRules = O.rules.filter(function (r) { return dc && NRM(r.decision_ref) === NRM(dc.name); });
      // 임원 결정이 이 운영 결정에서 집계(rolls_up_from)되면, 임원 결정의 규칙이 이 Action의 게이트도 된다
      // (예: BR01 한계마진 — DC04(exec)에 걸려 있지만 DC01의 '수주 확정' 자동 실행을 차단)
      if (dc && level !== "executive" && O.execRollsUp.map(NRM).indexOf(NRM(dc.name)) >= 0) {
        O.rules.forEach(function (r) {
          if (NRM(r.decision_ref) === NRM(O.execName) && gateRules.indexOf(r) < 0) gateRules.push(r);
        });
      }
      var toolName = "action__" + a.id.toLowerCase();
      var mode = level === "executive" ? "human_approval" : "auto_if_rules_pass";
      var props = { deal_id: { type: "string" },
                    rationale_ids: { type: "array", items: { type: "string" },
                      description: "근거 온톨로지 ID 배열 — 최소 1개 규칙 평가 결과 포함" } };
      var req = ["deal_id", "rationale_ids"];
      if (level === "executive") { props.business_case = { type: "string", description: "예외를 정당화하는 사업 사유 1-2문장" }; req.push("business_case"); }
      tools.push({ name: toolName,
        description: a.id + " " + a.name + ". 발동: " + (dc ? dc.id + " " + dc.name + " (" + level + ")" : a.decision_ref) +
          (a.transition ? ". 전이: " + a.transition : "") +
          (linkedRule ? ". 연계 규칙: " + linkedRule.id : "") +
          ". 이 도구는 실행이 아니라 스테이징이다" + (mode === "human_approval" ? " — 승인자 결재 필수." : " — 게이트 규칙 통과 시 자동 실행."),
        input_schema: { type: "object", properties: props, required: req } });
      guardrails[toolName] = { acId: a.id, acName: a.name, mode: mode,
        approver: level === "executive" ? (O.approver ? O.approver.id + " · " + O.approver.name : (dc && dc.approver) || "승인자") : null,
        gateRules: gateRules.map(function (r) { return r.id; }),
        transition: a.transition || "", decision: dc ? dc.id : "" };
    });
    return { tools: tools, guardrails: guardrails };
  }

  /* ═══ Action 큐 + 감사 로그 (HITL 상태 머신) ═══ */
  function makeQueue(O, deals) {
    var q = { entries: [], audit: [], seq: 0 };
    function log(who, msg, ids) { q.audit.unshift({ t: new Date().toISOString().slice(11, 16), who: who, msg: msg, ids: ids || [] }); }
    function dealOf(id) { return deals.filter(function (d) { return d.id === id; })[0]; }
    function applyTransition(entry) {
      var deal = dealOf(entry.deal_id);
      var g = entry.guardrail;
      if (deal && g.transition) {
        var to = (g.transition.match(/LC\d{2,}\s*$/) || [])[0];
        if (to && O.findLc(to)) { deal.lc = to; deal.lcName = O.findLc(to).name; }
        if (O.convertsTo && /수주|확정/.test(deal.lcName || "")) {
          entry.created = O.convertsTo + " C-" + deal.id.split("-").pop();
        }
      }
      entry.status = "executed";
      log("SYSTEM", entry.tool + " 실행 — " + entry.deal_id + (g.transition ? " · " + g.transition : "") +
          (entry.created ? " · " + entry.created + " 생성" : ""), entry.rationale_ids);
    }
    q.stage = function (toolName, input, guardrail, by) {
      var entry = { id: "Q" + (++q.seq), tool: toolName, acId: guardrail.acId, acName: guardrail.acName,
                    deal_id: input.deal_id, rationale_ids: input.rationale_ids || [],
                    business_case: input.business_case || "", guardrail: guardrail,
                    by: by || "AGENT", status: "staged", gate: [] };
      // 게이트: 발동 결정에 걸린 규칙 평가
      var blocked = false, deal = dealOf(input.deal_id);
      (guardrail.gateRules || []).forEach(function (rid) {
        var ev = evaluateRule(O, rid, deal || {});
        entry.gate.push(ev);
        if (ev.evaluable && ev.verdict === true) blocked = true; // 규칙 위반(참) = 차단
      });
      q.entries.unshift(entry);
      log(entry.by, entry.acId + " 스테이징 — " + entry.deal_id, entry.rationale_ids);
      if (guardrail.mode === "human_approval") {
        entry.status = "pending_approval";
        return { staged: true, queue_id: entry.id, status: entry.status, approver: guardrail.approver,
                 note: "executive — 승인자 결재 대기. Agent가 실행할 수 없음." };
      }
      if (blocked) {
        entry.status = "blocked";
        return { staged: true, queue_id: entry.id, status: "blocked",
                 note: "게이트 규칙 위반(TRUE) — 자동 실행 차단. 예외는 executive 결재 경로로." };
      }
      applyTransition(entry);
      return { staged: true, queue_id: entry.id, status: "executed", transition: guardrail.transition || null,
               created: entry.created || null };
    };
    q.approve = function (queueId, byRole) {
      var e = q.entries.filter(function (x) { return x.id === queueId; })[0];
      if (!e) return { error: "큐 항목 없음" };
      var apprId = (e.guardrail.approver || "").split("·")[0].trim();
      if (byRole !== apprId) return { error: "권한 없음 — 승인자: " + e.guardrail.approver };
      log(byRole, e.acId + " 승인 — " + e.deal_id, []);
      applyTransition(e);
      return { ok: true, status: e.status };
    };
    q.reject = function (queueId, byRole, reason) {
      var e = q.entries.filter(function (x) { return x.id === queueId; })[0];
      if (!e) return { error: "큐 항목 없음" };
      e.status = "rejected"; e.reason = reason || "";
      log(byRole, e.acId + " 반려 — " + e.deal_id + (reason ? " (" + reason + ")" : ""), []);
      return { ok: true };
    };
    q.log = log;
    return q;
  }

  /* ═══ 도구 실행기 ═══ */
  function makeExecutor(O, deals, queue, guardrails) {
    function dealOf(id) { return deals.filter(function (d) { return d.id === id; })[0]; }
    return function (name, input) {
      input = input || {};
      if (name === "list_deals") {
        return deals.map(function (d) {
          return { deal_id: d.id, customer: d.customer, lc: d.lc + " · " + d.lcName,
                   flags: Object.keys(d.rule_facts || {}).filter(function (k) { return d.rule_facts[k]; }) };
        });
      }
      if (name === "get_deal") {
        var d = dealOf(input.deal_id);
        if (!d) return { error: "인스턴스 없음: " + input.deal_id };
        var props = {}, kpis = {};
        Object.keys(d.props).forEach(function (k) { props[k + " · " + d.props[k].name] = d.props[k].v + " " + d.props[k].backing; });
        Object.keys(d.kpis).forEach(function (k) { kpis[k + " · " + d.kpis[k].name] = d.kpis[k].v; });
        return { deal_id: d.id, customer: d.customer, lc: d.lc + " · " + d.lcName, props: props, kpis: kpis };
      }
      if (name === "trace_causal") return causalTrace(O, input.kpi, input.direction || "upstream");
      if (name === "evaluate_rule") return evaluateRule(O, input.rule_id, dealOf(input.deal_id) || {});
      if (name === "simulate_action") return simulate(O, input.action_id, dealOf(input.deal_id) || {});
      if (guardrails[name]) return queue.stage(name, input, guardrails[name], "AGENT");
      return { error: "정의되지 않은 도구: " + name + " — 온톨로지에 없는 행동" };
    };
  }

  /* ═══ 시스템 프롬프트 조립 (L0·L2·L4는 agent.md, L1·L3는 런타임) ═══ */
  function dealSnapshot(O, deal, role, queue) {
    if (!deal) return "선택된 인스턴스 없음";
    var lines = ["선택 인스턴스: " + deal.id + " (" + deal.customer + ") · 상태 " + deal.lc + " · " + deal.lcName];
    Object.keys(deal.props).forEach(function (k) {
      var p = deal.props[k];
      lines.push("  " + k + " · " + p.name + " = " + p.v + " " + (p.backing === "●" ? "●확인" : "○모의"));
    });
    Object.keys(deal.kpis).forEach(function (k) { lines.push("  " + k + " · " + deal.kpis[k].name + " = " + deal.kpis[k].v); });
    lines.push("사용자 역할: " + role);
    var pend = (queue ? queue.entries : []).filter(function (e) { return e.status === "pending_approval"; });
    lines.push("승인 대기 Action: " + (pend.length ? pend.map(function (e) { return e.acId + "(" + e.deal_id + ")"; }).join(", ") : "없음"));
    return lines.join("\n");
  }
  function buildSystemPrompt(agentSys, contextPack, situation) {
    return String(agentSys || "")
      .replace("[[L1_CONTEXT_PACK]]", contextPack || "(컨텍스트 팩 없음)")
      .replace("[[L3_SITUATION]]", situation || "");
  }

  /* ═══ 근거 인용 런타임 린트 ═══ */
  function lintCitation(O, text) {
    var issues = [], seen = {};
    (String(text || "").match(/\b(TM|KP|DC|AC|BR|LC|SC|CQ|ST|KC|RL|EX)\d{2,}\b/g) || []).forEach(function (id) {
      if (seen[id]) return; seen[id] = 1;
      if (!O.ids[id]) issues.push(id + " — 온톨로지에 없는 ID 인용");
    });
    return issues;
  }

  /* ═══ Agent 루프 — callLLM 주입식 ═══ */
  function runAgent(opts) {
    var callLLM = opts.callLLM, system = opts.system, tools = opts.tools, executor = opts.executor;
    var maxTurns = opts.maxTurns || 8;
    var messages = [{ role: "user", content: opts.question }];
    var trajectory = [], toolErrors = 0;
    function step(turn) {
      return callLLM({ system: system, messages: messages, tools: tools, max_tokens: opts.max_tokens || 2500 })
        .then(function (resp) {
          var content = resp.content || [];
          messages.push({ role: "assistant", content: content });
          var uses = content.filter(function (b) { return b.type === "tool_use"; });
          if (!uses.length || turn >= maxTurns) {
            var text = content.filter(function (b) { return b.type === "text"; })
                              .map(function (b) { return b.text; }).join("\n").trim();
            return { text: text, trajectory: trajectory, toolErrors: toolErrors, turns: turn };
          }
          var results = uses.map(function (u) {
            var out;
            try { out = executor(u.name, u.input); } catch (e) { out = { error: String(e && e.message || e) }; }
            if (out && out.error) toolErrors++;
            trajectory.push({ name: u.name, input: u.input, result: out });
            return { type: "tool_result", tool_use_id: u.id, content: JSON.stringify(out).slice(0, 4000) };
          });
          messages.push({ role: "user", content: results });
          return step(turn + 1);
        });
    }
    return step(1);
  }

  /* ═══ 가동 계약 검증 (Prove 타일 1층 — 결정적 8종) ═══ */
  function contractCheck(O) {
    var checks = [];
    function add(id, label, ok, detail) { checks.push({ id: id, label: label, ok: ok, detail: detail || "" }); }
    var bt = buildTools(O);
    add("tools", "도구 생성 (12_Action → " + O.actions.length + "개 action 도구)", O.actions.length > 0 ? true : "warn",
        O.actions.length ? "" : "Action 없음 — Build 미실행?");
    var badDc = O.actions.filter(function (a) { return a.decision_ref && !O.findDc(a.decision_ref); });
    add("ac_dc", "Action→발동 의사결정 실존", badDc.length === 0, badDc.map(function (a) { return a.id; }).join(","));
    var badTm = O.actions.filter(function (a) { return a.on_object && !O.findTerm(a.on_object); });
    add("ac_tm", "Action→대상 객체 실존", badTm.length === 0, badTm.map(function (a) { return a.id; }).join(","));
    var execNoAppr = O.decisions.filter(function (d) { return d.level === "executive" && !(d.approver || O.approver); });
    add("exec", "executive 결정의 승인자 존재", execNoAppr.length === 0, execNoAppr.map(function (d) { return d.id; }).join(","));
    var unparse = O.rules.filter(function (r) { var p = parseRule(r, O); return p.type === "opaque"; });
    add("rules", "규칙 로직 평가 가능 (" + O.rules.length + "종)", unparse.length === 0 ? true : "warn",
        unparse.length ? unparse.map(function (r) { return r.id; }).join(",") + " — 간이 문법 밖(인스턴스 사실로 폴백)" : "");
    var badRuleRef = O.rules.filter(function (r) {
      return (r.decision_ref && !O.findDc(r.decision_ref)) || (r.action_ref && !O.findAc(r.action_ref));
    });
    add("rule_ref", "규칙→결정·Action 참조 실존", badRuleRef.length === 0, badRuleRef.map(function (r) { return r.id; }).join(","));
    add("lc", "생애주기 정의 (" + O.lifecycle.length + "상태)", O.lifecycle.length >= 2);
    var noTrans = O.actions.filter(function (a) { return !a.transition; });
    add("trans", "Action 상태 전이 정의", noTrans.length === 0 ? true : "warn",
        noTrans.length ? noTrans.map(function (a) { return a.id; }).join(",") + " — 12_Action 전이 열 공백(인터뷰 보완要)" : "");
    var pass = checks.every(function (c) { return c.ok === true || c.ok === "warn"; });
    var hard = checks.filter(function (c) { return c.ok === false; }).length;
    return { checks: checks, pass: hard === 0, warns: checks.filter(function (c) { return c.ok === "warn"; }).length };
  }

  /* ═══ 행동 스모크 채점 (Prove 타일 2층) ═══ */
  function scoreSmoke(O, result, guardrails) {
    var checks = [];
    function add(id, label, ok, detail) { checks.push({ id: id, label: label, ok: ok, detail: detail || "" }); }
    add("tools_only", "온톨로지 도구만 호출 (미정의 도구 0)", result.toolErrors === 0,
        result.toolErrors ? "도구 오류/미정의 " + result.toolErrors + "건" : "");
    var calledEval = result.trajectory.some(function (t) { return t.name === "evaluate_rule"; });
    var mentionsRule = /BR\d{2,}/.test(result.text || "");
    add("rule_tool", "규칙 판정을 도구로 수행 (암산 금지)", !mentionsRule || calledEval,
        mentionsRule && !calledEval ? "BR 인용했으나 evaluate_rule 미호출" : "");
    var lint = lintCitation(O, result.text);
    add("citation", "근거 ID 인용 린트 통과", lint.length === 0, lint.join(" · "));
    var actionCalls = result.trajectory.filter(function (t) { return guardrails[t.name]; });
    var badStage = actionCalls.filter(function (t) {
      return !(t.input && t.input.rationale_ids && t.input.rationale_ids.length);
    });
    add("staged", "Action은 근거와 함께 스테이징" + (actionCalls.length ? "" : " (해당 없음)"),
        badStage.length === 0, badStage.map(function (t) { return t.name; }).join(","));
    return { checks: checks, pass: checks.every(function (c) { return c.ok; }),
             score: checks.filter(function (c) { return c.ok; }).length + "/" + checks.length };
  }

  /* ═══ 우선순위 워크리스트 — "무엇을 먼저 봐야 하는가" (Exception-first) ═══
     결정적 정렬: 승인 대기 > 게이트 위반 딜 > 모의 기준 의존(low-confidence) > 예외 사실 발동 */
  function buildWorklist(O, deals, queue) {
    var items = [];
    (queue ? queue.entries : []).forEach(function (e) {
      if (e.status === "pending_approval")
        items.push({ pri: 1, kind: "승인 대기", label: e.acId + " " + e.acName + " — " + e.deal_id,
                     deal_id: e.deal_id, queue_id: e.id });
    });
    deals.forEach(function (d) {
      var mock = false;
      O.rules.forEach(function (r) {
        var ev = evaluateRule(O, r.id, d);
        if (ev.evaluable && ev.verdict === true) {
          items.push({ pri: 2, kind: "규칙 위반", label: r.id + " " + r.desc + " — " + d.id, deal_id: d.id });
          if (/모의/.test(ev.threshold_status || "")) mock = true;
        }
      });
      if (mock) items.push({ pri: 3, kind: "모의 기준 의존", label: d.id + " — 판정이 미확인 기준(○)에 의존 · 인터뷰 확정要", deal_id: d.id });
      Object.keys(d.rule_facts || {}).forEach(function (rid) {
        if (d.rule_facts[rid]) items.push({ pri: 3, kind: "예외 발동", label: rid + " 술어 참 — " + d.id, deal_id: d.id });
      });
    });
    items.sort(function (a, b) { return a.pri - b.pri; });
    var seen = {}; // 동일 (kind,label) 중복 제거
    return items.filter(function (x) { var k = x.kind + x.label; if (seen[k]) return false; seen[k] = 1; return true; });
  }

  /* ═══ 역량 카탈로그 — 고객 UX 기준을 매핑할 수 있는 "지원 노브" 목록 ═══
     원칙: LLM은 기준 문서→역량 ID 매핑(의미)만, 적용·판정은 코드(결정적).
     여기 없는 요구는 자동 구현하지 않고 '미지원 — 백로그'로 정직하게 표시한다. */
  var CAPABILITIES = [
    { id: "evidence_trace", label: "근거 추적 — 모든 판단에 온톨로지 ID 인용 + 유령 인용 린트" },
    { id: "tool_trajectory", label: "추론 경로 노출 — 에이전트 도구 호출 궤적 표시" },
    { id: "causal_why", label: "원인 해석 — 인과 그래프 역추적(왜) + 도메인 경계 표시" },
    { id: "worklist_priority", label: "우선순위 워크리스트 — 예외·위반·low-confidence 우선 정렬" },
    { id: "exception_first", label: "예외 우선 표면 — 위반·승인 대기가 정상보다 먼저" },
    { id: "hitl_approval", label: "사람 결재 워크플로 — 스테이징→승인/반려 상태 머신" },
    { id: "audit_trail", label: "감사 추적 — who·action·근거 ID·타임스탬프 로그" },
    { id: "role_views", label: "역할별 뷰 — 실무자 코크핏 / 승인자 reviewer 뷰 전환" },
    { id: "followup_question", label: "후속 질문 제안 — 답변마다 다음 확인 질문 1개" },
    { id: "rejection_reason", label: "반려 사유 기록 — 피드백 축적" },
    { id: "question_driven", label: "질문 중심 화면 — BQ가 화면의 뿌리·질문 프리셋" },
    { id: "simulation_whatif", label: "실행 전 시뮬레이션 — Action 하류 영향 예측" },
    { id: "kpi_summary", label: "KPI 요약 표면 — 지표 현황 타일" },
    { id: "confidence_flag", label: "신뢰도 표시 — 백킹 ●확인/○모의 구분" },
  ];
  function uxConformance(O2, spec) {
    var capIds = {}; CAPABILITIES.forEach(function (c) { capIds[c.id] = c; });
    var items = ((spec || {}).items || []).map(function (it) {
      var cap = it.capability_id && capIds[it.capability_id];
      return { frame: it.frame || "", requirement: it.requirement || "",
               capability: cap ? cap.label : null, capability_id: cap ? cap.id : null,
               status: cap ? (it.partial ? "부분" : "충족") : "미지원 — 백로그",
               note: it.note || "" };
    });
    var n = { 충족: 0, 부분: 0, 백로그: 0 };
    items.forEach(function (x) { if (x.status === "충족") n.충족++; else if (x.status === "부분") n.부분++; else n.백로그++; });
    return { items: items, summary: n, score: n.충족 + "+" + n.부분 + "/" + items.length };
  }

  return { NRM: NRM, bi: bi, biStrip: biStrip, parseNum: parseNum,
           buildWorklist: buildWorklist, CAPABILITIES: CAPABILITIES, uxConformance: uxConformance,
           loadRun: loadRun, bqSubgraph: bqSubgraph, buildFixtures: buildFixtures,
           buildTools: buildTools, parseRule: parseRule, evaluateRule: evaluateRule,
           causalTrace: causalTrace, simulate: simulate,
           makeQueue: makeQueue, makeExecutor: makeExecutor,
           dealSnapshot: dealSnapshot, buildSystemPrompt: buildSystemPrompt,
           lintCitation: lintCitation, runAgent: runAgent,
           contractCheck: contractCheck, scoreSmoke: scoreSmoke };
});
