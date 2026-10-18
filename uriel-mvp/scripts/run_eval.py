"""Score the engine against a case's answer_key.json.

    python scripts/run_eval.py                      # sample case, rule-based extractor
    python scripts/run_eval.py data/sample_case llm # same case with your language model

Prints precision and recall for each kind of link. Read the "missed" and "extra"
lists by hand: they tell you whether to fix the prompt, the matching or the rules.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from uriel.parsing import load_case_dir  # noqa: E402
from uriel.pipeline import analyze  # noqa: E402


def key(docs, relation, field):
    return (tuple(sorted(docs)), relation, field)


def evaluate(case_dir: Path, extractor: str = "rules") -> dict:
    config, docs = load_case_dir(case_dir)
    analysis = analyze(docs, config, extractor=extractor)
    by_id = {c.claim_id: c for c in analysis.claims}

    found = {key([by_id[l.claim_a].doc_id, by_id[l.claim_b].doc_id], l.relation, l.field)
             for l in analysis.links}
    answer = json.loads((case_dir / "answer_key.json").read_text(encoding="utf-8"))
    expected = {key(e["docs"], e["relation"], e["field"]) for e in answer["expected_links"]}

    per_relation = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for k in found & expected:
        per_relation[k[1]]["tp"] += 1
    for k in found - expected:
        per_relation[k[1]]["fp"] += 1
    for k in expected - found:
        per_relation[k[1]]["fn"] += 1

    def ratio(a, b):
        return round(a / b, 2) if b else None

    report = {}
    for rel, c in per_relation.items():
        report[rel] = {**c, "precision": ratio(c["tp"], c["tp"] + c["fp"]),
                       "recall": ratio(c["tp"], c["tp"] + c["fn"])}
    tp, fp, fn = len(found & expected), len(found - expected), len(expected - found)
    return {"overall": {"tp": tp, "fp": fp, "fn": fn,
                        "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn)},
            "by_relation": report, "missed": sorted(expected - found), "extra": sorted(found - expected),
            "claims_found": len(analysis.claims)}


if __name__ == "__main__":
    case = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data" / "sample_case"
    mode = sys.argv[2] if len(sys.argv) > 2 else "rules"
    r = evaluate(case, mode)
    print(f"Case: {case.name}   extractor: {mode}   claims extracted: {r['claims_found']}")
    o = r["overall"]
    print(f"Overall   precision={o['precision']}  recall={o['recall']}  (found right={o['tp']}, false alarms={o['fp']}, missed={o['fn']})")
    for rel, c in sorted(r["by_relation"].items()):
        print(f"  {rel:<11} precision={c['precision']}  recall={c['recall']}  tp={c['tp']} fp={c['fp']} fn={c['fn']}")
    for label in ("missed", "extra"):
        if r[label]:
            print(f"\n{label.upper()}:")
            for docs, rel, field in r[label]:
                print(f"  {rel}/{field}: {' vs '.join(docs)}")
