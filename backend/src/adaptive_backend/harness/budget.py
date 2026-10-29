"""Shared semantic call ceilings and durable cross-process spending reservations."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any
import hashlib
from contextvars import ContextVar
from time import time
from uuid import uuid4
from ..durable_work import now


@dataclass(slots=True)
class InferenceCall:
    label: str
    route: str
    granted: bool
    index: int
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SemanticBudget:
    """Hard per-transaction ceiling for semantic/model invocations.

    Every semantic model call must reserve a slot here *before* calling a provider.
    The object is intentionally tiny and process-local: it protects one learner
    transaction, while durable request/idempotency logic remains elsewhere.
    """

    def __init__(self, max_calls: int, *, decision_id: str | None = None,
                 parent: "SemanticBudget | None" = None, ledger=None, root_id: str | None = None):
        if max_calls < 0:
            raise ValueError("max_calls must be >= 0")
        self.max_calls = int(max_calls)
        self.decision_id = decision_id
        self._used = 0
        self._calls: list[InferenceCall] = []
        self._lock = Lock()
        self._parent = parent
        self.ledger = ledger
        self.root_id = root_id

    def child(self, max_calls: int) -> "SemanticBudget":
        """Sub-budget enforcing a local ceiling and sharing the root ledger.

        The child cannot increase its parent's global capacity. Every provider
        invocation appears in the parent's snapshot, including denied calls.
        """
        return SemanticBudget(max_calls, decision_id=self.decision_id, parent=self)

    @property
    def used(self) -> int:
        return self._used

    @property
    def remaining(self) -> int:
        own = max(0, self.max_calls - self._used)
        return min(own, self._parent.remaining) if self._parent is not None else own

    def take(self, label: str, *, route: str) -> bool:
        """Reserve one call. Returns False without incrementing when exhausted."""
        with self._lock:
            if self._used >= self.max_calls:
                self._calls.append(
                    InferenceCall(label=label, route=route, granted=False, index=self._used + 1)
                )
                return False
            if self._parent is not None and not self._parent.take(label, route=route):
                self._calls.append(InferenceCall(label=label, route=route, granted=False, index=self._used + 1))
                return False
            if self._parent is None and self.ledger is not None:
                if not self.ledger.reserve(self.root_id, label=label, route=route):
                    self._calls.append(InferenceCall(label=label, route=route, granted=False, index=self._used + 1))
                    return False
            self._used += 1
            self._calls.append(
                InferenceCall(label=label, route=route, granted=True, index=self._used)
            )
            ACTIVE_BUDGET.set(self)
            return True

    def snapshot(self) -> dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "max_calls": self.max_calls,
            "used": self._used,
            "remaining": self.remaining,
            "durable": self.ledger.snapshot(self.root_id) if self.ledger is not None else None,
            "calls": [
                {
                    "label": call.label,
                    "route": call.route,
                    "granted": call.granted,
                    "index": call.index,
                    "timestamp": call.timestamp,
                }
                for call in self._calls
            ],
        }


ACTIVE_ROOT: ContextVar[tuple | None] = ContextVar('ovael_inference_root', default=None)
ACTIVE_BUDGET: ContextVar[SemanticBudget | None] = ContextVar('ovael_semantic_budget', default=None)


class BudgetDenied(ValueError):
    pass


class BudgetLedger:
    def __init__(self, db, settings):
        self.db, self.settings = db, settings

    def open(self, *, root_id, user_id, request_hash, calls=3, duration=45):
        tokens=calls*(self.settings.model_input_token_limit+self.settings.model_output_token_limit)
        with self.db.transaction():
            self.db.execute("""INSERT INTO inference_roots(root_id,user_id,request_hash,max_calls,max_tokens,
                max_cost_micros,deadline,created_at) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(root_id) DO NOTHING""",
                (root_id,user_id,request_hash,calls,tokens,self.settings.request_cost_limit_micros,time()+duration,now()))
            row=self.db.fetchone('SELECT * FROM inference_roots WHERE root_id=?',(root_id,))
            if (row['user_id'],row['request_hash'],row['max_calls'])!=(user_id,request_hash,calls):
                raise BudgetDenied('Budget identity does not match this operation')
        return dict(row)

    def reserve(self, root_id, *, label, route):
        tokens=self.settings.model_input_token_limit+self.settings.model_output_token_limit
        cost=tokens*self.settings.model_token_cost_micros
        day=datetime.now(timezone.utc).strftime('%Y-%m-%d')
        with self.db.transaction():
            row=self.db.fetchone('SELECT * FROM inference_roots WHERE root_id=?',(root_id,))
            if not row:
                return None
            windows=[('global:'+day,self.settings.global_daily_cost_micros),
                     ('account:'+hashlib.sha256(row['user_id'].encode()).hexdigest()+':'+day,self.settings.account_daily_cost_micros)]
            for window,limit in windows:
                self.db.execute('INSERT INTO spending_windows(window_id) VALUES(?) ON CONFLICT(window_id) DO NOTHING',(window,))
            # Lock windows in a fixed order; rollback every reservation if any
            # bound denies this call. No retry can replenish a root or daily cap.
            try:
                with self.db.transaction():
                    for window,limit in windows:
                        if self.db.execute("""UPDATE spending_windows SET reserved_cost_micros=reserved_cost_micros+?
                            WHERE window_id=? AND reserved_cost_micros+?<=?""",(cost,window,cost,limit))!=1:
                            raise BudgetDenied('Daily inference quota exhausted')
                    if self.db.execute("""UPDATE inference_roots SET used_calls=used_calls+1,
                        reserved_tokens=reserved_tokens+?,reserved_cost_micros=reserved_cost_micros+?
                        WHERE root_id=? AND cancelled=0 AND deadline>? AND used_calls<max_calls
                        AND reserved_tokens+?<=max_tokens AND reserved_cost_micros+?<=max_cost_micros""",
                        (tokens,cost,root_id,time(),tokens,cost))!=1:
                        raise BudgetDenied('Inference root exhausted, cancelled, or expired')
                    reservation=uuid4().hex
                    self.db.execute("""INSERT INTO inference_reservations(reservation_id,root_id,label,route,tokens,cost_micros,created_at)
                        VALUES(?,?,?,?,?,?,?)""",(reservation,root_id,label[:120],route[:80],tokens,cost,now()))
                    return reservation
            except BudgetDenied:
                return None

    def begin_request(self,root_id):
        with self.db.transaction():
            row=self.db.fetchone("SELECT deadline,cancelled FROM inference_roots WHERE root_id=?",(root_id,))
            if not row or row['cancelled'] or row['deadline']<=time():
                raise BudgetDenied('Model request has no active budget')
            suffix=' FOR UPDATE SKIP LOCKED' if self.db.dialect=='postgresql' else ''
            reservation=self.db.fetchone("SELECT reservation_id FROM inference_reservations WHERE root_id=? AND status='reserved' ORDER BY created_at LIMIT 1"+suffix,(root_id,))
            if not reservation or self.db.execute("UPDATE inference_reservations SET status='sending' WHERE reservation_id=? AND status='reserved'",(reservation['reservation_id'],))!=1:
                raise BudgetDenied('A model request must reserve a fresh call first')
            return reservation['reservation_id'],row['deadline']

    def usage(self,reservation_id,input_tokens,output_tokens):
        # Unknown/failed requests remain fully reserved. No automatic refunds.
        self.db.execute("""UPDATE inference_reservations SET actual_input_tokens=?,actual_output_tokens=?,status='observed'
            WHERE reservation_id=? AND status='sending'""",
            (max(0,int(input_tokens)),max(0,int(output_tokens)),reservation_id))

    def snapshot(self, root_id):
        row=self.db.fetchone("""SELECT max_calls,used_calls,max_tokens,reserved_tokens,max_cost_micros,
            reserved_cost_micros,deadline,cancelled FROM inference_roots WHERE root_id=?""",(root_id,))
        return dict(row) if row else {}
