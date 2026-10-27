"""SAM's scoped subject graph and IRIS's derived, read-only gap report.

No model can write learner observations through this module. Graph extraction
produces proposals only; a scoped human approval or validator commits edges.
"""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4
from typing import Any

from .database import Database
from .causal_gap import CausalGapEngine
from .evidence_policy import provenance


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SubjectWorkspace:
    LANGUAGES = {"en", "hi", "hi-en"}
    # Canonical curriculum relations used by LearnerEngine and retrieval.
    # Public API accepts friendly lower-case names but persists only canonical IDs.
    RELATIONS = {"prerequisite", "related", "part_of", "applies_to"}
    CANONICAL = {"prerequisite": "PREREQUISITE_OF", "related": "RELATED_TO",
                 "part_of": "PART_OF", "applies_to": "APPLIES_TO"}

    def __init__(self, db: Database, gaps: CausalGapEngine):
        self.db = db
        self.gaps = gaps

    def ensure_subject(self, subject_id: str) -> dict:
        row = self.db.fetchone("SELECT * FROM subjects WHERE subject_id=?", (subject_id,))
        if not row:
            raise ValueError("Unknown subject")
        return dict(row)

    def preferences(self, user_id: str, subject_id: str) -> dict[str, str]:
        self.ensure_subject(subject_id)
        row = self.db.fetchone("SELECT language FROM subject_workspaces WHERE user_id=? AND subject_id=?", (user_id, subject_id))
        return {"language": row["language"] if row else "en"}

    def set_language(self, user_id: str, subject_id: str, language: str) -> dict:
        if language not in self.LANGUAGES:
            raise ValueError("Supported languages: en, hi, hi-en")
        self.ensure_subject(subject_id)
        if not self._personalization(user_id):
            raise ValueError("Enable personalization to persist subject preferences")
        self.db.execute("""INSERT INTO subject_workspaces(user_id,subject_id,language,updated_at)
             VALUES(?,?,?,?) ON CONFLICT(user_id,subject_id) DO UPDATE SET
             language=excluded.language,updated_at=excluded.updated_at""",
             (user_id, subject_id, language, now()))
        return self.preferences(user_id, subject_id)

    def _personalization(self, user_id: str) -> bool:
        row = self.db.fetchone("SELECT personalization_enabled FROM privacy_settings WHERE user_id=?", (user_id,))
        return row is None or bool(row["personalization_enabled"])

    def graph(self, user_id: str, subject_id: str, *, course_id: str | None = None) -> dict[str, Any]:
        subject = self.ensure_subject(subject_id)
        if course_id:
            course = self.db.fetchone("SELECT subject_id FROM courses WHERE course_id=?", (course_id,))
            if not course or course["subject_id"] != subject_id:
                raise ValueError("Course does not belong to subject")
        concepts = self.db.fetchall("SELECT concept_id,name,description FROM concepts WHERE subject_id=? ORDER BY name", (subject_id,))
        edges = self.db.fetchall("""SELECT e.source_concept_id,e.target_concept_id,e.relation,e.strength,e.metadata_json
            FROM concept_edges e JOIN concepts c ON c.concept_id=e.source_concept_id
            JOIN concepts t ON t.concept_id=e.target_concept_id
            WHERE c.subject_id=? AND t.subject_id=? ORDER BY e.source_concept_id,e.target_concept_id""", (subject_id, subject_id))
        overlay = self.db.fetchall("""SELECT source_concept_id,target_concept_id,relation,strength,metadata_json
                  FROM harness_course_edges WHERE course_id=? ORDER BY source_concept_id,target_concept_id""",
                  (course_id,)) if course_id else []
        personalized = self._personalization(user_id)
        states = self.db.fetchall("""SELECT cs.concept_id,cs.mastery_belief,cs.confidence,cs.evidence_count,cs.status
            FROM concept_state cs JOIN concepts c ON c.concept_id=cs.concept_id
            WHERE cs.user_id=? AND c.subject_id=?""", (user_id, subject_id)) if personalized else []
        states_by_id = {r["concept_id"]: dict(r) for r in states}
        # Evidence events are read-only graph nodes, never diagnoses. Keep a
        # bounded privacy-preserving projection: no answer text or media blobs.
        observed = self.db.fetchall("""SELECT event_id,primary_concept_id,concept_ids_json,correct,score,
                   evidence_strength,mistake_type,timestamp,metadata_json
              FROM learning_events WHERE user_id=? AND subject_id=?
              ORDER BY timestamp DESC,event_id DESC LIMIT 120""",
              (user_id, subject_id)) if personalized else []
        evidence_nodes = []
        evidence_edges = []
        known = {r["concept_id"] for r in concepts}
        for event in observed:
            if event["primary_concept_id"] not in known:
                continue
            meta = self.db.loads(event["metadata_json"], {})
            meta = meta if isinstance(meta, dict) else {}
            signal = provenance(meta, correct=event["correct"], score=event["score"])
            node = {
                "id": event["event_id"], "kind": "observed_attempt",
                "status": "evaluated" if event["correct"] is not None or event["score"] is not None else "observed_ungraded",
                "timestamp": event["timestamp"],
                "correct": bool(event["correct"]) if event["correct"] is not None else None,
                "score": float(event["score"]) if event["score"] is not None else None,
                "evidence_strength": float(event["evidence_strength"]),
                "mistake_type": event["mistake_type"],
                "hint_count": signal.hints, "attempt_count": signal.attempts,
                "assistance_status": signal.independence,
                "evidence_quality_flags": list(signal.reasons),
                "item_id": signal.item_id,
                "provenance": "learning_events",
            }
            evidence_nodes.append(node)
            tagged = self.db.loads(event["concept_ids_json"], [])
            tagged = tagged if isinstance(tagged,list) else []
            assessed = list(dict.fromkeys([event["primary_concept_id"]] +
                        [key for key in tagged if isinstance(key,str)]))[:10]
            for concept in assessed:
                if concept in known:
                    evidence_edges.append({"from":node["id"],"to":concept,
                        "relation":"assessed_concept",
                        "evidence_role":"primary" if concept == event["primary_concept_id"] else "tagged"})
        hypotheses = self.db.fetchall('''SELECT h.target_concept_id,h.gap_concept_id,h.probability,h.source,h.updated_at
                FROM gap_hypotheses h JOIN concepts t ON t.concept_id=h.target_concept_id
                JOIN concepts g ON g.concept_id=h.gap_concept_id
                WHERE h.user_id=? AND t.subject_id=? AND g.subject_id=?
                ORDER BY h.probability DESC LIMIT 100''' ,(user_id,subject_id,subject_id)) if personalized else []
        return {
            "subject_id": subject_id, "subject_name": subject["name"], "course_id": course_id,
            "personalization_enabled": personalized,
            "nodes": [dict(r) | {"learning_state": states_by_id.get(r["concept_id"])} for r in concepts],
            "edges": ([dict(r) | {"metadata": self.db.loads(r["metadata_json"], {}), "scope": "subject"} for r in edges]
                      + [dict(r) | {"metadata": self.db.loads(r["metadata_json"], {}), "scope": "course"} for r in overlay]),
            "evidence_nodes": evidence_nodes,
            "evidence_edges": evidence_edges,
            "diagnostic_hypotheses": [dict(r) | {"status":"unverified_hypothesis"} for r in hypotheses],
            "evidence_projection_limit": 120,
            "evidence_count": sum(int(r["evidence_count"]) for r in states),
            "source_of_truth": "curriculum edges plus validated learner-state projections",
            "warning": "Mastery values are estimates, not independently proven abilities.",
        }

    def gap_report(self, user_id: str, subject_id: str) -> dict[str, Any]:
        self.ensure_subject(subject_id)
        if not self._personalization(user_id):
            return {'subject_id':subject_id,'cases':[], 'mistake_history':[],
                    'markdown':'# Learning gaps\n\nPersonalization is disabled.\n',
                    'personalization_enabled':False}
        stored = self.gaps.list_cases(user_id=user_id,subject_id=subject_id)
        cases = list(stored['cases'])
        # Recorded mistake events are not equivalent to explanatory hypotheses.
        rows = self.db.fetchall('''SELECT e.event_id,e.primary_concept_id,c.name AS concept_name,
              e.correct,e.score,e.timestamp,e.mistake_type,e.metadata_json
              FROM learning_events e JOIN concepts c ON c.concept_id=e.primary_concept_id
              WHERE e.user_id=? AND e.subject_id=? AND
              (e.correct=0 OR (e.score IS NOT NULL AND e.score<0.5))
              ORDER BY e.timestamp DESC,e.event_id DESC LIMIT 100''',(user_id,subject_id))
        history = []
        for r in rows:
            meta = self.db.loads(r['metadata_json'],{})
            signal = provenance(meta,correct=r['correct'],score=r['score'])
            history.append({'event_id':r['event_id'],'timestamp':r['timestamp'],
                 'concept_id':r['primary_concept_id'],'concept_name':r['concept_name'],
                 'mistake_type':r['mistake_type'] or 'unspecified',
                 'score':float(r['score']) if r['score'] is not None else None,
                 'assistance_status':signal.independence,'item_id':signal.item_id,
                 'diagnosis':'not implied by this observation'})
        revisions = self.db.fetchall('''SELECT c.case_id,r.revision_no,r.created_at
              FROM causal_gap_cases c JOIN causal_gap_revisions r ON r.case_id=c.case_id
              WHERE c.user_id=? AND c.subject_id=?
              ORDER BY r.created_at DESC LIMIT 100''',(user_id,subject_id))
        def safe(value):
            return str(value or '').replace('\n',' ').replace('\r',' ').replace('`',"'").strip()[:180]
        output = [f'# Learning gaps — {safe(subject_id)}','',
                  '_Observed attempts differ from provisional diagnostic causes._','',
                  '## Diagnostic investigations']
        if not cases:
            output.append('No saved investigations. This does not demonstrate mastery.')
        for case in cases:
            label = safe(case.get('concept_name') or case.get('target_concept_id') or 'Unknown')
            status = safe(case.get('status','unverified'))
            cause = safe(case.get('cause_label') or 'Unknown')
            evidence = 'abstained' if case.get('abstained') else 'heuristic, not verified'
            check = safe(case.get('falsification_check') or 'Collect independent evidence')
            output.extend(['',f'### {label}',f'- Status: {status}',f'- Suspected cause: {cause}',
                           f'- Certainty: {evidence}',f'- Next check: {check}',
                           f"- Case: `{safe(case.get('case_id'))}`"])
        output.extend(['','## Evaluated mistake history (latest 100)',
                       '_Raw answers are intentionally omitted._'])
        if not history:
            output.append('No evaluated incorrect attempts in the retained evidence.')
        for event in history:
            output.append(f"- {safe(event['timestamp'])} — **{safe(event['concept_name'])}** "
                f"({safe(event['mistake_type'])}); assistance: {safe(event['assistance_status'])}; "
                f"question: {safe(event['item_id'] or 'unknown')}; event: `{safe(event['event_id'])}`")
        output.extend(['','## Diagnostic revision references',
                       '_Revisions are stored as immutable snapshots._'])
        for revision in revisions:
            output.append(f"- {safe(revision['created_at'])}: case `{safe(revision['case_id'])}` "
                          f"revision {int(revision['revision_no'])}")
        return {'subject_id':subject_id,'cases':cases,'mistake_history':history,
                'revision_references':[dict(r) for r in revisions],
                'markdown':'\n'.join(output)+'\n', 'personalization_enabled':True,
                'calibration_state':stored.get('calibration_state'), 'mistake_history_limit':100}

    def propose_edge(self, *, user_id: str, subject_id: str, source_id: str,
                     target_id: str, relation: str, evidence_ref: str, course_id: str | None = None) -> dict:
        self.ensure_subject(subject_id)
        relation = str(relation).lower()
        if relation not in self.RELATIONS or source_id == target_id:
            raise ValueError("Invalid graph relation or self-edge")
        if not evidence_ref.strip() or len(evidence_ref) > 512:
            raise ValueError("Graph proposals require bounded source provenance")
        for identifier in (source_id, target_id):
            row = self.db.fetchone("SELECT subject_id FROM concepts WHERE concept_id=?", (identifier,))
            if not row or row["subject_id"] != subject_id:
                raise ValueError("Cross-subject or unknown concept")
        if course_id:
            row = self.db.fetchone("SELECT subject_id FROM courses WHERE course_id=?", (course_id,))
            if not row or row["subject_id"] != subject_id:
                raise ValueError("Cross-subject course")
        proposal_id = str(uuid4())
        self.db.execute("""INSERT INTO harness_graph_proposals(
            proposal_id,owner_user_id,subject_id,course_id,source_id,target_id,relation,evidence_ref,status,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (proposal_id,user_id,subject_id,course_id,source_id,target_id,self.CANONICAL[relation],evidence_ref,"pending",now()))
        return {"proposal_id": proposal_id, "status": "pending", "authoritative": False}

    def approve_edge(self, *, user_id: str, proposal_id: str) -> dict:
        # Caller must separately establish teacher/subject ownership. No agent
        # may invoke this method as a result of a generated prompt.
        with self.db.transaction():
            row = self.db.fetchone("SELECT * FROM harness_graph_proposals WHERE proposal_id=? AND owner_user_id=?", (proposal_id,user_id))
            if not row:
                raise ValueError("Proposal not found or outside authorization scope")
            if row["status"] != "pending":
                raise ValueError("Proposal is not pending")
            subject = self.ensure_subject(row["subject_id"])
            if subject.get("owner_user_id") != user_id:
                raise ValueError("Only the owner of a private subject can approve curriculum edges")
            if row["relation"] == "PREREQUISITE_OF" and self._has_prerequisite_path(row["target_id"], row["source_id"], course_id=row["course_id"]):
                raise ValueError("Prerequisite cycle rejected")
            if row["course_id"]:
                course = self.db.fetchone("SELECT owner_user_id,subject_id FROM courses WHERE course_id=?", (row["course_id"],))
                if not course or course["owner_user_id"] != user_id or course["subject_id"] != row["subject_id"]:
                    raise ValueError("Course approval requires its authorized owner")
                self.db.execute("""INSERT OR IGNORE INTO harness_course_edges(
                    course_id,source_concept_id,target_concept_id,relation,strength,metadata_json)
                    VALUES(?,?,?,?,?,?)""", (row["course_id"],row["source_id"],row["target_id"],row["relation"],0.5,
                                  self.db.dumps({"source":"owner_approved_course_proposal", "evidence_ref":row["evidence_ref"],"proposal_id":proposal_id})))
            else:
                self.db.execute("""INSERT OR IGNORE INTO concept_edges(
                    source_concept_id,target_concept_id,relation,strength,metadata_json)
                    VALUES(?,?,?,?,?)""", (row["source_id"],row["target_id"],row["relation"],0.5,
                                        self.db.dumps({"source": "approved_proposal", "evidence_ref": row["evidence_ref"], "proposal_id": proposal_id})))
            self.db.execute("UPDATE harness_graph_proposals SET status='approved',reviewed_at=? WHERE proposal_id=?", (now(),proposal_id))
        return {"proposal_id": proposal_id, "status": "approved", "authoritative": True}

    def _has_prerequisite_path(self, start: str, target: str, *, course_id: str | None = None) -> bool:
        # Traversal with visited nodes guarantees termination even for legacy cyclic data.
        seen: set[str] = set()
        stack = [start]
        while stack:
            current = stack.pop()
            if current == target:
                return True
            if current in seen:
                continue
            seen.add(current)
            if len(seen) > 10000:
                raise ValueError("Graph too large for safe prerequisite validation")
            rows = self.db.fetchall("SELECT target_concept_id FROM concept_edges WHERE source_concept_id=? AND relation='PREREQUISITE_OF'", (current,))
            stack.extend(r["target_concept_id"] for r in rows)
            if course_id:
                scoped = self.db.fetchall("""SELECT target_concept_id FROM harness_course_edges
                    WHERE course_id=? AND source_concept_id=? AND relation='PREREQUISITE_OF'""", (course_id,current))
                stack.extend(r["target_concept_id"] for r in scoped)
        return False

    def approve_concept(self, *, user_id: str, proposal_id: str) -> dict:
        """Human-authorized acceptance of a source-supported concept candidate."""
        with self.db.transaction():
            row = self.db.fetchone('''SELECT * FROM harness_concept_proposals
                          WHERE proposal_id=? AND owner_user_id=?''', (proposal_id,user_id))
            if not row:
                raise ValueError('Concept proposal not found or not owned')
            if row['status'] != 'pending':
                raise ValueError('Concept proposal is no longer pending')
            subject = self.ensure_subject(row['subject_id'])
            if subject.get('owner_user_id') != user_id:
                raise ValueError('Only the subject owner may approve concepts')
            chunk = self.db.fetchone('''SELECT content,course_id FROM knowledge_chunks
                WHERE chunk_id=? AND owner_user_id=? AND subject_id=? AND verified=1''',
                (row['chunk_id'],user_id,row['subject_id']))
            if not chunk or chunk['course_id'] != row['course_id'] or row['source_quote'] not in chunk['content']:
                raise ValueError('Source citation is missing, changed or unverifiable')
            if row['course_id']:
                course = self.db.fetchone('''SELECT 1 FROM courses WHERE course_id=? AND subject_id=? AND owner_user_id=?''',
                         (row['course_id'],row['subject_id'],user_id))
                if not course:
                    raise ValueError('Source course owner mismatch')
            clash = self.db.fetchone('''SELECT concept_id FROM concepts WHERE subject_id=? AND LOWER(TRIM(name))=LOWER(?)''',
                                    (row['subject_id'],row['name']))
            if clash:
                raise ValueError('Name collides with an existing concept; resolve manually')
            cid = 'harness:'+str(uuid4())
            self.db.execute('''INSERT INTO concepts(concept_id,subject_id,name,description,
                       bkt_params_json,metadata_json) VALUES(?,?,?,?,?,?)''',
                       (cid,row['subject_id'],row['name'],row['description'],'{}',
                        self.db.dumps({'source':'approved_concept_candidate','chunk_id':row['chunk_id'],
                          'proposal_id':proposal_id,'course_id':row['course_id'],
                          'source_quote':row['source_quote']})))
            self.db.execute('''UPDATE harness_concept_proposals
                       SET status='approved',reviewed_at=?,approved_concept_id=? WHERE proposal_id=?''',
                       (now(),cid,proposal_id))
        return {'proposal_id':proposal_id,'concept_id':cid,'status':'approved'}

    def stream_gap_markdown(self, user_id: str, subject_id: str):
        """Stream the entire retained mistake history without a fixed 100-row cap.

        The interactive JSON report remains bounded. This export intentionally
        excludes raw answers and uses cursor pagination to avoid a large memory
        allocation for long-lived learners.
        """
        self.ensure_subject(subject_id)
        yield '# Learning gaps — ' + str(subject_id).replace('\n',' ')[:128] + '\n\n'
        if not self._personalization(user_id):
            yield 'Personalization is disabled. No learner evidence exported.\n'
            return
        summary = self.gaps.list_cases(user_id=user_id,subject_id=subject_id)
        yield '## Diagnostic hypotheses\n\n'
        if not summary['cases']:
            yield 'No active investigations. This does not prove mastery.\n'
        for case in summary['cases']:
            concept = str(case.get('concept_name') or case.get('target_concept_id') or 'Unknown').replace('\n',' ')[:160]
            cause = str(case.get('cause_label') or 'Unknown').replace('\n',' ')[:160]
            confidence = 'abstained' if case.get('abstained') else 'provisional heuristic'
            yield f'- {concept}: {cause} [{confidence}]; case {case.get("case_id")}\n'
        yield '\n## Complete retained evaluated-mistake history\n\n'
        yield '_Recorded evaluated attempts, not inferred causes. No raw response text._\n\n'
        last_timestamp = None
        last_event_id = None
        while True:
            params = [user_id,subject_id]
            tail = ''
            if last_timestamp is not None:
                tail = ' AND (e.timestamp < ? OR (e.timestamp = ? AND e.event_id < ?))'
                params.extend([last_timestamp,last_timestamp,last_event_id])
            rows = self.db.fetchall('''SELECT e.event_id,e.timestamp,e.correct,e.score,
                         e.mistake_type,e.metadata_json,c.name AS concept_name
                    FROM learning_events e JOIN concepts c ON c.concept_id=e.primary_concept_id
                    WHERE e.user_id=? AND e.subject_id=?
                    AND (e.correct=0 OR (e.score IS NOT NULL AND e.score<0.5))'''
                    + tail + ''' ORDER BY e.timestamp DESC,e.event_id DESC LIMIT 250''', tuple(params))
            if not rows:
                break
            for r in rows:
                meta = self.db.loads(r['metadata_json'],{})
                signal = provenance(meta,correct=r['correct'],score=r['score'])
                clean = lambda v: str(v or 'unknown').replace('\n',' ').replace('\r',' ').replace('`',"'")[:160]
                yield (f"- {clean(r['timestamp'])}: {clean(r['concept_name'])}, "
                       f"error: {clean(r['mistake_type'])}, "
                       f"assistance: {signal.independence}, "
                       f"question: {clean(signal.item_id)}, event: {clean(r['event_id'])}\n")
            last_timestamp = rows[-1]['timestamp']
            last_event_id = rows[-1]['event_id']
        yield '\n## Case revision history\n\n'
        last_date, last_id = None, None
        while True:
            params = [user_id,subject_id]
            tail = ''
            if last_date is not None:
                tail = ' AND (r.created_at < ? OR (r.created_at = ? AND r.revision_id < ?))'
                params.extend([last_date,last_date,last_id])
            rows = self.db.fetchall('''SELECT c.case_id,r.revision_id,r.revision_no,r.created_at
                  FROM causal_gap_cases c JOIN causal_gap_revisions r ON r.case_id=c.case_id
                  WHERE c.user_id=? AND c.subject_id=?'''+tail+
                  ''' ORDER BY r.created_at DESC,r.revision_id DESC LIMIT 250''',tuple(params))
            if not rows:
                break
            for r in rows:
                yield f"- {r['created_at']}: case {r['case_id']} revision {r['revision_no']}\n"
            last_date,last_id=rows[-1]['created_at'],rows[-1]['revision_id']
