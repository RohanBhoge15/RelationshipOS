"""Stage 7: Feedback Loop — User responses update system weights and learning."""
import sqlite3
import json
from datetime import datetime
from config import DB_PATH


def record_feedback(action_id: int, response: str) -> dict:
    """Record user feedback on an action (accept/dismiss/edit)."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Update action status
    new_status = {
        "accept": "accepted",
        "dismiss": "dismissed",
        "edit": "edited",
        "snooze": "snoozed",
    }.get(response, "resolved")

    c.execute(
        "UPDATE actions SET status = ?, resolved_at = ? WHERE id = ?",
        (new_status, datetime.now().isoformat(), action_id),
    )

    # Record in feedback table
    c.execute(
        "INSERT INTO feedback (action_id, response, timestamp) VALUES (?, ?, ?)",
        (action_id, response, datetime.now().isoformat()),
    )

    conn.commit()
    conn.close()

    return {"action_id": action_id, "new_status": new_status}


def get_feedback_stats() -> dict:
    """Analyze feedback patterns to improve future decisions."""
    conn = sqlite3.connect(DB_PATH)

    total = conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]
    if total == 0:
        conn.close()
        return {"total_feedback": 0, "acceptance_rate": 0, "patterns": []}

    accepted = conn.execute(
        "SELECT COUNT(*) FROM feedback WHERE response='accept'"
    ).fetchone()[0]
    dismissed = conn.execute(
        "SELECT COUNT(*) FROM feedback WHERE response='dismiss'"
    ).fetchone()[0]

    # Per-contact acceptance rates
    per_contact = conn.execute("""
        SELECT a.contact,
               SUM(CASE WHEN f.response='accept' THEN 1 ELSE 0 END) as accepts,
               SUM(CASE WHEN f.response='dismiss' THEN 1 ELSE 0 END) as dismissals,
               COUNT(*) as total
        FROM feedback f
        JOIN actions a ON f.action_id = a.id
        GROUP BY a.contact
    """).fetchall()

    # Per action-type acceptance
    per_type = conn.execute("""
        SELECT a.action_type,
               SUM(CASE WHEN f.response='accept' THEN 1 ELSE 0 END) as accepts,
               COUNT(*) as total
        FROM feedback f
        JOIN actions a ON f.action_id = a.id
        GROUP BY a.action_type
    """).fetchall()

    conn.close()

    return {
        "total_feedback": total,
        "acceptance_rate": round(accepted / total * 100, 1) if total > 0 else 0,
        "dismissal_rate": round(dismissed / total * 100, 1) if total > 0 else 0,
        "per_contact": [
            {"contact": r[0], "accepts": r[1], "dismissals": r[2], "total": r[3]}
            for r in per_contact
        ],
        "per_action_type": [
            {"type": r[0], "accepts": r[1], "total": r[2],
             "rate": round(r[1] / r[2] * 100, 1) if r[2] > 0 else 0}
            for r in per_type
        ],
    }
