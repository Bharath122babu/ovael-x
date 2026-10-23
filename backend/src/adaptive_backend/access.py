"""Shared server-side authorization for memory and agent capabilities."""
from __future__ import annotations


class ScopeDenied(ValueError):
    pass


def require_scope(db, user_id: str, subject_id: str, course_id: str | None = None):
    user = db.fetchone("SELECT user_id FROM users WHERE user_id=? AND disabled=0", (user_id,))
    subject = db.fetchone("SELECT subject_id,owner_user_id FROM subjects WHERE subject_id=?", (subject_id,))
    if not user or not subject:
        raise ScopeDenied("This learning workspace is unavailable")
    if subject_id.startswith('USR:') and not subject['owner_user_id']:
        raise ScopeDenied('This private subject has no active owner')
    if course_id:
        course = db.fetchone("""SELECT c.course_id FROM courses c
            JOIN subjects s ON s.subject_id=c.subject_id
            LEFT JOIN course_enrollments e ON e.course_id=c.course_id AND e.learner_user_id=? AND e.status='active'
            WHERE c.course_id=? AND c.subject_id=? AND (c.owner_user_id=? OR e.learner_user_id=?)
            AND (c.subject_id NOT LIKE 'USR:%' OR s.owner_user_id=c.owner_user_id)""",
            (user_id, course_id, subject_id, user_id, user_id))
        if not course:
            raise ScopeDenied("Course access is unavailable or has been revoked")
    elif subject["owner_user_id"] and subject["owner_user_id"] != user_id:
        enrolled = db.fetchone("""SELECT 1 FROM courses c JOIN course_enrollments e ON e.course_id=c.course_id
            WHERE c.subject_id=? AND c.owner_user_id=? AND e.learner_user_id=? AND e.status='active'""",
            (subject_id, subject["owner_user_id"], user_id))
        if not enrolled:
            raise ScopeDenied("Subject access is unavailable or has been revoked")


def consented(db, user_id: str) -> bool:
    row = db.fetchone("SELECT personalization_enabled FROM privacy_settings WHERE user_id=?", (user_id,))
    return bool(row and row["personalization_enabled"])
