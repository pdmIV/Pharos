# Research and evaluation

The prototype investigates detection reliability, understandable policy explanations, and user-perceived usefulness. It is an experimental apparatus, not evidence of explanation accuracy or usefulness by itself.

## Dataset and labeling

`backend/tests/fixtures/synthetic_pairs.json` contains nine explicitly synthetic regression pairs: sharing expansion, arbitration, termination, retention, advertising/consent, administrative contact changes, formatting-only changes, identical documents and removed deletion language. Each includes exact expected old/new evidence spans, topic labels, direction and a provisional significance assessment. These are authored regression expectations and have **not been independently human reviewed**. `review_status` and `reviewer` preserve that distinction. Do not report their results as a validated legal benchmark.

The bundled full real OTA captures form separate integration examples. Tests verify complete source integrity, actual training-language amendments, capture/commit metadata, and end-to-end replay. The latest GitHub example is a link-label change, useful for detecting administrative edits without overstating consequences. The corpus is small and cannot support general conclusions about all services or privacy policies.

Before measuring explanation accuracy, recruit independent reviewers. Have them annotate exact before/after spans, applicable labels, direction, possible consequences, uncertainty and significance. Record reviewer identity, date and disagreements, then adjudicate them. Freeze the source versions and dataset hash before evaluating models. Model-generated text is never a reference label.

## Repeatable measurements

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate.py --mode deterministic
# Explicitly enables requests to the configured model; requires AI_ENABLED=true.
.\.venv\Scripts\python.exe scripts/evaluate.py --mode both --output artifacts/comparison.json
```

Deterministic evaluation reports exact change-span precision/recall, case-level exact category agreement, citation validity and latency. Precision/recall are exact grouped-clause matches against the synthetic draft annotations; alternative valid grouping can score differently. Topic agreement is lexical agreement with those draft expectations, not legal correctness. The report stores input dataset hash and algorithm versions.

LLM mode evaluates the same cases and persists source versions, reports, request inputs, prompt/schema, attempts, outputs and validation status in a sibling `evaluation.db`. It records model topic agreement, direction agreement, valid interpretation counts, exact evidence-reference counts, latency, token totals when reported and estimated cost when configured. These measurements include local cache reuse; rerun into a new output directory to measure uncached latency/cost. Cached calls retain their original model latency and usage and are not new API charges.

Optional `--reviews path/to/reviews.json` attaches independently authored accuracy assessments keyed by fixture ID. It does not generate or assume those judgments. Without reviews, explanation accuracy is null. Valid evidence references are necessary but do not establish explanation accuracy. Report validation success alongside coverage, since rejecting difficult cases can otherwise inflate apparent reliability.

The checked-in deterministic baseline is `docs/evaluation-baseline.json`. Its scores describe regression consistency on nine synthetic fixtures only. There are no empirical user-study outcomes or external-model accuracy claims yet.

## User study protocol

Use a within-participant comparison of raw old/new text, deterministic diff, and diff plus validated AI explanation. Counterbalance condition order and policy examples. Record time to identify an amendment, comprehension questions grounded in exact clauses, perceived clarity/usefulness (1–5), uncertainty awareness, and preference with a reason. Ask whether users can locate the source evidence and distinguish estimated relevance from fact.

Before collecting responses, obtain the university's applicable study approval and participant consent. Collect only the necessary study data and avoid account credentials or sensitive personal details. Analyze disagreements and hallucinations separately from perceived helpfulness. Preserve negative feedback and failures in the research debrief. This repository defines the protocol but has no participant recruitment, survey delivery or invented results.
