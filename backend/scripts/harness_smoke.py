"""Zero-provider demonstration of the safe OVAEL-X harness contract.

Usage: cd backend && PYTHONPATH=src python scripts/harness_smoke.py
"""
from __future__ import annotations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from adaptive_backend.database import Database
from adaptive_backend.subjects import seed_dsa
from adaptive_backend.inference import SemanticBudget
from adaptive_backend.harness_runtime import XHarness
from adaptive_backend.practice_controller import PracticeController
from adaptive_backend.subject_workspace import SubjectWorkspace
from adaptive_backend.causal_gap import CausalGapEngine

with TemporaryDirectory() as folder:
    db = Database(Path(folder) / "smoke.db")
    db.initialize()
    seed_dsa(db)
    harness = XHarness(db)
    practice = PracticeController(db)
    memory = SubjectWorkspace(db, CausalGapEngine(db))
    manifest = harness.manifest(role="teaching", user_id="demonstrator", subject_id="DSA",
                                concept_id="binary_search", course_id=None,
                                decision_id="demo-task", objective="Explain binary search boundaries",
                                language="hi-en", model_call_cap=0)
    budget = SemanticBudget(0, decision_id="demo-task")
    result = harness.execute(manifest, budget, lambda subbudget: {
        "message": "No model was used; waiting for an authorized explanation worker.",
        "model_calls": subbudget.used,
    })
    print(json.dumps({
        "harness": result.trace,
        "practice": practice.advise(user_id="demonstrator", subject_id="DSA",
                                   concept_id="binary_search",learner_intent="answer",diagnosis={}).to_dict(),
        "graph": {"subject_id": memory.graph("demonstrator", "DSA")["subject_id"],
                  "evidence_nodes": memory.graph("demonstrator", "DSA")["evidence_nodes"]},
        "gap_markdown": memory.gap_report("demonstrator", "DSA")["markdown"],
        "budget": budget.snapshot(),
    }, indent=2))
