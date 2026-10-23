"""Compatibility import; implementation lives in harness/contracts.py."""
from .harness.contracts import WORKER_DEADLINE, time_left

__all__ = ['WORKER_DEADLINE', 'time_left']
