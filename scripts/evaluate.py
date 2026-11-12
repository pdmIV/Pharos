"""Repeatable draft-fixture evaluation. No model calls unless --mode llm/both."""
import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.analysis.diff import DIFF_VERSION, clauses, compare
from app.analysis.interpreter import PROMPT_VERSION
from app.config import ROOT, Settings
from app.database import database
from app.documents.normalizer import NORMALIZER_VERSION, normalize
from app.documents.storage import save_document
from app.schemas import PolicyMetadata, PolicyVersionMetadata, ReplayRequest
from app.services.pipeline import replay


def evaluate(mode="deterministic", output=None, reviews=None):
    cases_path = ROOT / "backend/tests/fixtures/synthetic_pairs.json"
    cases = json.loads(cases_path.read_text())
    settings = Settings()
    if mode != "deterministic" and not (settings.ai_enabled and settings.llm_endpoint and settings.llm_model):
        raise ValueError("LLM evaluation requires an explicitly enabled and configured AI endpoint.")
    output = Path(output or ROOT / "artifacts/evaluation.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    engine, sessions = database(f"sqlite:///{(output.parent / 'evaluation.db').resolve().as_posix()}")
    assessments = json.loads(Path(reviews).read_text()) if reviews else {}
    results = []
    for case in cases:
        source_hash = hashlib.sha256((case["old"] + case["new"]).encode()).hexdigest()[:10]
        policy_id = f"evaluation-{case['id']}-{source_hash}"
        policy = PolicyMetadata(policy_id=policy_id, service_name="Synthetic research fixtures", policy_type="Policy", provenance="synthetic")
        old = normalize(case["old"], policy, PolicyVersionMetadata(policy_id=policy_id, version_id="old"))
        new = normalize(case["new"], policy, PolicyVersionMetadata(policy_id=policy_id, version_id="new"))
        started = time.perf_counter()
        changes = compare(old, new)
        latency = (time.perf_counter() - started) * 1000
        detected = {(c.change_type, c.old_text, c.new_text) for c in changes}
        expected = {(c["type"], c["old"], c["new"]) for c in case["expected"]}
        predicted = {c.value for change in changes for c in change.categories}
        gold_categories = set(case["categories"])
        refs = [(side, cid, text) for c in changes for side, ids, text in [("old", c.old_clause_ids, c.old_text), ("new", c.new_clause_ids, c.new_text)] for cid in ids]
        row = {"case_id": case["id"], "provenance": case["provenance"], "reference_review_status": case["review_status"], "true_positives": len(detected & expected), "false_positives": len(detected - expected), "false_negatives": len(expected - detected), "classification_exact_match": predicted == gold_categories, "expected_categories": sorted(gold_categories), "detected_categories": sorted(predicted), "valid_text_evidence": sum(clauses(old if side == "old" else new).get(cid, "__missing__") in (text or "") for side, cid, text in refs), "text_evidence_count": len(refs), "deterministic_latency_ms": round(latency, 3)}
        if mode != "deterministic":
            with sessions.begin() as db:
                save_document(db, old); save_document(db, new)
                report = replay(db, ReplayRequest(policy_id=policy_id, old_version_id="old", new_version_id="new", analysis_mode="llm"), settings)
                valid = [a for a in report.analyses if a.status == "valid" and a.result]
                row["llm"] = {"analysis_ids": [a.id for a in report.analyses], "validation_success_count": len(valid), "interpretation_attempt_count": len(report.analyses), "evidence_reference_count": sum(len(a.result.evidence) for a in valid), "classification_exact_match": {cat.value for a in valid for cat in a.result.categories} == gold_categories, "direction_agreement": all(a.result.change_direction == case["direction"] for a in valid) if valid else None, "latency_ms": report.latency_ms, "reported_total_tokens": sum(a.usage.get("total_tokens", 0) for a in report.analyses), "estimated_cost_usd": sum(a.estimated_cost_usd for a in report.analyses) if report.analyses and all(a.estimated_cost_usd is not None for a in report.analyses) else None, "human_explanation_accuracy": assessments.get(case["id"]), "errors": report.errors}
        results.append(row)
    tp = sum(r["true_positives"] for r in results)
    fp = sum(r["false_positives"] for r in results)
    fn = sum(r["false_negatives"] for r in results)
    valid = sum(r["valid_text_evidence"] for r in results)
    count = sum(r["text_evidence_count"] for r in results)
    result = {"timestamp": datetime.now(timezone.utc).isoformat(), "mode": mode, "dataset_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(), "normalizer_version": NORMALIZER_VERSION, "diff_version": DIFF_VERSION, "prompt_version": PROMPT_VERSION, "reference_status": "Draft authored regression expectations; not a human-reviewed benchmark", "metrics": {"cases": len(results), "text_change_precision": tp / (tp + fp) if tp + fp else None, "text_change_recall": tp / (tp + fn) if tp + fn else None, "classification_exact_match": sum(r["classification_exact_match"] for r in results) / len(results), "evidence_reference_validity": valid / count if count else None, "human_explanation_accuracy": None if not assessments else assessments}, "cases": results}
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    engine.dispose()
    print(json.dumps(result["metrics"], indent=2))
    print(f"Saved full results: {output}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["deterministic", "llm", "both"], default="deterministic")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--reviews", type=Path, help="Optional JSON mapping case IDs to independent human accuracy assessments")
    args = parser.parse_args()
    evaluate(args.mode, args.output, args.reviews)
