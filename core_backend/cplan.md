# CLAUDE.md

Guidance for working in this repository. Read `Plan.md` for the full project plan and direction.

## Project overview

An **AI-driven evacuation *scenario* generator**. It reads an IFC/BIM building model and produces a
structured, whole-building **evacuation scenario** (JSON + plain-English description) describing how the
structure would be evacuated under defined conditions — occupant load per space, nearest exits, routes,
bottlenecks — in **≥2 variants** (base case + one-exit-discounted).

It **generates scenarios; it does not run simulations.** No evacuation-time / RSET / ASET / smoke
modelling.

> **Direction (supervisor-directed, 2026-07 — supersedes several earlier rules below):**
> 1. **Visible regulation gate.** The building is checked against the selected regulation FIRST and shown a
>    clear **PASS/FAIL** (`regulation_gate` in `uk_regulation_checking.py`). Any hard threshold violation
>    FAILS and **blocks** scenario generation; manual-review items are surfaced but do not block.
> 2. **The AI decides the scenarios.** Scenario conditions (how many people, which/how many exits open vs
>    discounted, occupancy state) are proposed by the model from the geometry — not hardcoded.
> 3. **LLM-produced numbers in one call.** Occupant load and travel distance are **estimated by the LLM**
>    (no longer computed by `occupancy.py` / `travel_distance.py`, which are retired), together with the
>    scenario set, in a **single** `with_structured_output(BuildingAnalysis)` API call. The model is still
>    **grounded** — fed the real extracted geometry and told to reason only over it.

## Tech stack

- **Python 3** (run from the project root).
- **IfcOpenShell** (`ifcopenshell`) — IFC/BIM parsing (`core_backend/ifc_parser.py`).
- **LangChain** — `langchain_anthropic` (`ChatAnthropic`), `langchain_mistralai` (`ChatMistralAI`),
  `langchain_core` (prompts, output parsers). Anthropic is preferred; Mistral is the fallback.
- **python-dotenv** — loads API keys / model / temperature from `.env`.
- **Streamlit** — frontend (`frontend/app.py`).
- Standard library for export (`json`, `xml.etree`).

There is **no `requirements.txt` yet** — add one when you touch dependencies. Known deps:
`ifcopenshell`, `langchain`, `langchain-anthropic`, `langchain-mistralai`, `langchain-core`,
`python-dotenv`, `streamlit`.

## Repository layout

```
evacuation_project/
├─ core_backend/
│  ├─ ifc_parser.py              # IfcOpenShell extraction → summary dict
│  ├─ uk_regulation_checking.py  # threshold checks → flags; hosts regulation_gate() PASS/FAIL
│  ├─ space_classifier.py        # dictionary + LLM use-type classification (LLM call #1)
│  ├─ egress.py                  # geometry only now: build_graph (final-exit + adjacency)
│  ├─ scenario_generation_llm.py # the single generation call (occupancy + distance + scenarios)
│  ├─ scenario_schema.py / validation.py  # JSON Schema + invariants/number fact-check
│  ├─ export_results.py          # JSON export of the whole-building object
│  ├─ eng_reg.json / wales_reg.json / ireland_reg.json / scotland_reg.json  # thresholds (gate + reference)
│  └─ documentation.md           # legacy running notes
│  # RETIRED: occupancy.py, travel_distance.py — occupant load & distance now come from the LLM
├─ frontend/
│  └─ app.py                     # Streamlit UI: two-step gated flow (check regulation → generate)
├─ Plan.md                       # full project plan (source of truth for direction)
└─ CLAUDE.md                     # this file
```

The UI is a **two-step gate**: (1) upload + *Check building against regulation* → PASS/FAIL; (2) on PASS
only, *Generate scenarios* runs the single AI call.

## How to run

Always run **from the project root** (imports are `from core_backend.<module> import ...`; the
Streamlit app inserts the project root onto `sys.path`).

```bash
# Frontend (main entry point)
streamlit run frontend/app.py

# Backend modules (each has a __main__ that accepts an IFC path arg)
python -m core_backend.ifc_parser "path/to/model.ifc"
python -m core_backend.uk_regulation_checking "path/to/model.ifc"
python -m core_backend.export_results "path/to/model.ifc"
```

Do **not** run modules as bare files (e.g. `python core_backend/uk_regulation_checking.py`) — the
`core_backend.` package imports will fail. Use `python -m core_backend.<module>` instead.

## Environment (.env — gitignored, never commit)

```
ANTHROPIC_API_KEY=...
ANTHROPIC_MODEL=claude-...
ANTHROPIC_TEMPERATURE=0
MISTRAL_API_KEY=...          # fallback provider (also read as `mistral`)
MISTRAL_MODEL=mistral-...
MISTRAL_TEMPERATURE=0
```

`select_llm()` in `scenario_generation_llm.py` picks Anthropic if `ANTHROPIC_API_KEY` is set, else
Mistral. Keep secrets out of source and out of commits.

## Data flow

`upload .ifc → parser_summary() → regulation_gate() PASS/FAIL (blocks on FAIL) → [PASS] space
classification (AI, call #1) → single generation call (AI, call #2: occupant load + travel distance +
AI-chosen scenarios + narrative) → validation & fact-check → JSON + narrative → Streamlit view`.
Regulation thresholds are now a **blocking gate**, not just a reference.

**Exported deliverable** (`export_records` in `export_results.py`): a flat array of six-field records, one
per scenario — `unique_id, description, relevant_ifc_element, regulatory_justification, ai_explanation,
scenario`. IFC elements are resolved deterministically (real exit/stair ids); `regulatory_justification`
and `ai_explanation` are LLM-produced (grounded by the jurisdiction's rule references). The full building
object (`export_json`) is kept as an in-app reference.

## Coding conventions

- Match the existing style: small pure functions, snake_case, module-level `__main__` blocks that take
  an IFC path via `sys.argv[1]` with a sensible default.
- Keep the parser the **single source of geometry**; downstream stages consume its `summary` dict.
- Every derived value must carry the **source IFC GUID** (or a stated method) so it is traceable.
- Convert units explicitly (the parser already applies `unit_util.calculate_unit_scale`; keep metres
  as the internal unit). Never assume mm vs m.
- Do not hardcode absolute Windows paths in committed code (the legacy `__main__` defaults point at a
  personal desktop — replace with a repo-relative sample or a required CLI arg when you touch them).

## Domain rules (safety-critical — do not violate)

- **The regulation gate IS a verdict now** (supervisor-directed): `regulation_gate` emits PASS/FAIL and
  blocks generation on any hard violation. This deliberately supersedes the earlier "never emit a
  compliance verdict" rule. Keep the verdict traceable — each violation carries its rule id + reference.
- **Never let missing data read as a pass.** Undecidable-from-IFC checks are `manual_review`
  (non-blocking) and per-space gaps go to `not_assessed` — never a silent `continue`.
- **Label approximations.** LLM-estimated travel distances are `approx`, not compliance-grade — carried in
  `travel_distance_basis` / `provenance.distance_method`.
- **Always produce ≥2 scenarios** (base + at least one degraded) — a single scenario is not a resilience test.

## AI / LLM usage rules

- **LLM produces the numbers now** (supervisor-directed): occupant load and travel distance are estimated
  by the model in the single call, superseding the earlier "numbers are computed, not invented" rule.
  Classification (call #1) and generation (call #2) are the two AI calls.
- **Ground the model** — feed it the extracted facts; it must never source building data itself. Even
  though it now produces the numbers, it must reason only over the supplied geometry (areas, centroids,
  storeys, exit positions).
- **Temperature 0** for reproducibility.
- **Fact-check narratives** — any number/clause in generated prose must appear verbatim in the
  structured record; otherwise quarantine it (`number_factcheck` in `validation.py`). The record it
  checks against is now the LLM's own structured output, so the fact-check guards prose-vs-fields
  consistency rather than prose-vs-computation.
- **Temperature 0** for reproducibility. Refer to the Anthropic/Claude model guidance and current model
  IDs when configuring providers.

## Testing & verification

- `tests/` holds `test_regulation_gate.py` (known-answer PASS/FAIL) and `test_validation_factcheck.py`
  (invented narrative numbers are quarantined), plus the classifier eval.
- Invariants asserted each run (`validation.py`): every occupiable space reachable or flagged; ≥2
  scenarios; occupant totals reconcile; `total occupants ≤ summed exit capacity`; distances non-negative.
- Evaluate the classifier with accuracy / confusion matrix on a hand-labelled space set.

## Do / Don't

- ✅ Run the regulation gate before generation; keep every output value traceable and assumptions explicit.
- ✅ Keep the LLM grounded — feed it geometry; forbid inventing rooms/exits/coordinates.
- ❌ Don't reintroduce the per-violation "scenario" model.
- ❌ Don't add simulation, RSET/ASET, or a formal graph library — out of scope (see `Plan.md` §12).
- ❌ Don't commit `.env`, `uploads/`, or personal absolute paths.
