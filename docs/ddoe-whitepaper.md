# Decision-Driven Ontology Engineering

> **A methodology for building enterprise ontologies that decisions actually use** · Whitepaper v0.1 draft (July 2026)
> Status: Sections 1–4 and 6–7 are complete drafts. Section 5 is reserved for measured results from the first reference engagement (shipbuilding EPC) and will be populated from instrumented data only.

---

## 1. Why enterprise ontology projects fail

Most enterprise ontology initiatives do not fail for technical reasons. They fail in one of four recognizable ways:

- **Boiling the ocean.** The project begins by modeling "the enterprise" — every system, every table, every department. Eighteen months later there is a beautiful diagram and no user.
- **The catalog trap.** The ontology is built bottom-up from what the data warehouse already contains. The result is a renamed data catalog: technically an ontology, semantically a mirror of yesterday's schemas, connected to no decision anyone makes.
- **Governance theater.** Definitions are agreed in workshops, recorded in slides, and never enforced anywhere a system can see. Two quarters later, three departments hold three incompatible meanings of "work order."
- **The demo cliff.** A vendor demo answers one question impressively. Scaling from the demo to operations fails because nothing in the demo constrained what should be built next, or when to stop.

Large language models make all four failures cheaper to reach. An LLM will happily generate a plausible five-hundred-element ontology in minutes — plausible being precisely the problem. Generation is no longer the bottleneck. **Agreement is.** The scarce resources are the client's confirmed knowledge, the reconciliation of that knowledge with what source systems can actually supply, and the discipline to protect agreements from being silently regenerated away.

Decision-Driven Ontology Engineering (DDOE) is a methodology built around that observation.

## 2. Five principles

**P1 — Decision-first.** Every object, property, link, and action must trace to a business question (BQ) and to a recurring decision that moves it. Elements that cannot name their decision are not built. This inverts the catalog trap: the ontology is the *demand side* of the enterprise, not a description of its supply.

**P2 — Operational-first.** The owner of a decision is a working-level department combination, not an executive. Executive metrics are aggregations of operational decisions; model the operational layer and the executive layer follows. In practice this means every core decision carries a named *who-combination*, a trigger, and the short list of inputs that are actually on the table when the decision is made.

**P3 — Standards for breadth, operations for depth.** Industry reference frames (APQC, SCOR, ISA-95, and peers) provide the map of end-to-end processes so nothing is invisibly missing. Depth — the properties that matter, the formulas, the source tables — comes only from the client's actual operations. Standards prevent blindness; they are never allowed to substitute for the client's reality.

**P4 — Walking skeleton.** One end-to-end slice (the *flagship*) is driven from question to live data before anything is widened. Every wave of work has an explicit stop condition, agreed in writing before the wave starts. Thin, complete, closed — then repeat.

**P5 — The signed ledger.** Agreements are created by human signature and changed only by human signature. LLMs draft; they never overwrite. What must not change is not *asked* to stay unchanged — it is structurally withheld from the model and mechanically guarded on the way back (Section 4).

## 3. The Wave model

DDOE proceeds in six waves. Each wave has a defined input, output, and signature gate, and each maps one-to-one onto a supporting toolchain panel.

| Wave | Name | Question it answers | Gate |
|---|---|---|---|
| 0 | **Aim** | Which single end-to-end slice do we drive first? | Sponsor signs the flagship |
| 1 | **Frame** | What is tracked, who decides, and when are we done? | Decision owners sign |
| 2 | **Build** | What ontology does the demand side imply? | none — output is a draft |
| 3 | **Merge** | Can the supply side actually back it? | **Joint Biz–Tech signature** |
| 4 | **Prove** | Does live data answer the flagship question? | Stop condition confirmed |
| 5 | **Scale** | What is the next slice? | Slice closed |

Two structural ideas run through the waves.

**The hourglass.** Business works top-down (standards → decisions → KPI formulas → required inputs); technology works bottom-up (source profiling → tables → columns → freshness). The two flows meet at a deliberate narrow point — the *neck* — which is Wave 3, Merge. Only what passes through the neck, with a joint signature, becomes ontology. Two named roles hold the two flows: the **Biz FDE** (forward-deployed business engineer) owns the top half; the **Tech FDE** owns the bottom half.

**Reverse derivation.** Wave 2 does not ask anyone to enumerate objects. It derives them: variables in signed KPI formulas become properties; the inputs of the signed core decision become properties; the anchor object's lifecycle becomes states and transition actions. Every derived element carries provenance — `client_adopted`, `standard_generated`, or `hypothesis` — and every hypothesis must face judgment in Merge. The ontology's first draft is therefore an *audit trail of demand*, not a brainstorm.

## 4. Governance for the LLM era

Merge is where DDOE differs most from both classical ontology engineering and from naive LLM generation. It runs as a convergence loop: **judge → agree → resolve → judge again**, with the count of unresolved gaps as the public progress metric.

**Judgment.** Demand-side elements are joined against the supply-side profile (a structured data-definition sheet owned by the Tech FDE). Each element is judged Match, Gap, Surplus, or Conflict. A judgment pass is the unit of measurement: one pass, one point on the convergence curve.

**Agreement — the ledger.** Non-matching elements go to joint review. Elements touching the flagship's KPI formulas or the core decision's inputs are graded *S-critical*; the signature gate requires all S-critical items resolved, while the long tail may remain deliberately deferred. Every resolution — supplement the data, replace with a derived calculation, redefine, exclude, adopt as a new opportunity — is recorded in a per-element **consensus ledger**, keyed by element identity, with the signer. The ledger changes through exactly two paths: a human signature, or automatic completion when a previously agreed supplement returns as Match in a later judgment pass. No model writes to it.

**Resolution — partial redesign under guard.** Items agreed for redesign are sent to an LLM — but only those items. Excluded elements are not mentioned in the prompt with an instruction to leave them alone; they are absent by construction. The returning patch passes a mechanical **merge guard** that blocks three moves regardless of how plausible they look: resurrecting an excluded element, modifying anything outside the agreed targets, and renaming existing elements (renames orphan every mapping and agreement attached to the old name). The guarded diff — modified, added, blocked — is displayed and merged only on explicit human approval, as a numbered *resolution round*.

**Why this matters.** Probabilistic regeneration breaks human agreements in four quiet ways: excluded elements reappear, renamed elements orphan their history, confirmed values drift, and re-judgment contradicts what was signed. Prompt-level politeness ("do not change X") is not governance. Structural withholding plus mechanical guards is. To our knowledge this combination — provenance-tagged generation, a signature-only ledger, and guarded partial redesign — is not described in existing ontology methodology literature, and we consider it DDOE's primary contribution.

**Instrumentation.** The toolchain records every judgment pass automatically: gap counts, resolution rate, rounds, signatures, timestamps. The engagement's headline is a sentence of the form *"Gaps N₀ → N in n judgment passes, r resolution rounds, w weeks, h hours of joint review."* The measurement protocol (what counts as a pass, when the curve resets, how human hours are logged) is fixed before the engagement starts.

## 5. Case study — shipbuilding EPC *(reserved for measured data)*

*This section will be populated exclusively from instrumented data (`run.json` metrics and the convergence-history sheet of the reconciliation workbook) of the first reference engagement: a Korean shipbuilding EPC, flagship slice "inquiry-to-contract" (pricing and delivery-date decision).*

| Headline metric | Value |
|---|---|
| Gap convergence (first → final judgment pass) | *TBD* |
| Judgment passes / resolution rounds | *TBD* |
| Calendar duration / joint-review hours | *TBD* |
| Property backing rate at close (share of properties with confirmed source columns) | *TBD* |
| KPI formulas rescued from boilerplate in the Frame workshop | *TBD (observed baseline: 103 of 130 client KPI formulas were boilerplate at intake)* |

*One qualitative note is already reportable: the intake finding above — 79% of client KPI definitions were non-computable boilerplate — motivated a mandatory KPI formula workshop in Wave 1, now part of the playbook.*

## 6. DDOE and adjacent approaches

| Approach | What it is good at | Where DDOE differs |
|---|---|---|
| **Enterprise architecture (TOGAF et al.)** | Comprehensive framing, governance bodies | DDOE ships one live slice before widening; gates are signatures on artifacts, not board meetings |
| **Data mesh / data products** | Ownership and productization of supply | DDOE models the *demand* side first; a data product is the answer, the decision is the question |
| **Semantic layer practice (dbt, Cube…)** | Metric consistency over warehouse tables | DDOE produces the semantic layer as one *output* (it exports to dbt), but adds decisions, actions, and lifecycle — things a metric store cannot carry |
| **Classical ontology engineering (OWL/Protégé lineage)** | Formal rigor, reasoning | DDOE trades logical completeness for decision coverage and adoption speed; it exports to formal schemas (LinkML) when rigor is needed |
| **LLM context engineering** | Fast, flexible agent grounding | DDOE is a *governed source* for it: the context pack export includes the signed ontology and — critically — the list of elements the review explicitly excluded, as an anti-hallucination guard |

DDOE is complementary to most of these: it is a front-end discipline for deciding *what deserves to exist*, and it deliberately exports into the formats those ecosystems consume.

## 7. Adoption path, and what DDOE does not claim

**Adoption.** A first engagement needs: one flagship slice, one Biz FDE, one Tech FDE with source-system access, a sponsor willing to sign a stop condition, and roughly one quarter. The playbook (companion document) specifies gates, workshop scripts, and failure patterns per wave.

**Honest limits.**
- **Evidence base is early.** One reference engagement, instrumented; convergence numbers will be published as measured, not projected (Section 5).
- **Cross-slice reconciliation is in design.** DDOE currently guarantees consistency *within* a slice. The promotion procedure for merging slices into a global ontology — same ledger discipline, applied between slices — is specified but not yet field-tested.
- **Input quality is a real dependency.** Where client KPI definitions are boilerplate, Wave 1 absorbs the cost of rebuilding them. The methodology makes this visible early; it does not make it free.
- **DDOE is not a reasoning framework.** It does not attempt OWL-grade logical inference; organizations needing formal reasoning should treat DDOE's output as input to that work.

---

*Decision-Driven Ontology Engineering (DDOE), v0.1. The methodology specification and workbook templates are published openly; the supporting toolchain and prompt assets are proprietary. Contact: jaemin.kim1187@gmail.com*
