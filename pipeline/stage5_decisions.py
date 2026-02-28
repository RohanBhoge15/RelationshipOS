"""Stage 5: Decision Engine — Rule-based + LLM reasoning for action selection."""
import sqlite3
import json
from datetime import datetime
from config import DB_PATH, DEFAULT_WEEKLY_ENERGY
from utils.llm_router import route_llm_json


def _load_all_data() -> list[dict]:
    """Load scores, features, and behavioral data for all contacts."""
    conn = sqlite3.connect(DB_PATH)
    contacts = []

    rows = conn.execute("""
        SELECT s.contact, s.health_score, s.decay_status, s.ghosting_risk, s.half_life_days,
               s.rhythm_score, s.reciprocity_score, s.recency_score, s.event_awareness,
               s.explanation,
               f.data as features,
               b.important_events, b.context_memory, b.communication_style, b.topics
        FROM scores s
        LEFT JOIN features f ON s.contact = f.contact
        LEFT JOIN behavioral_analysis b ON s.contact = b.contact
    """).fetchall()

    for r in rows:
        contacts.append({
            "name": r[0],
            "health_score": r[1],
            "decay_status": r[2],
            "ghosting_risk": r[3],
            "half_life_days": r[4],
            "rhythm_score": r[5],
            "reciprocity_score": r[6],
            "recency_score": r[7],
            "event_awareness": r[8],
            "explanation": r[9],
            "features": json.loads(r[10]) if r[10] else {},
            "important_events": json.loads(r[11]) if r[11] else [],
            "context_memory": json.loads(r[12]) if r[12] else [],
            "communication_style": json.loads(r[13]) if r[13] else {},
            "topics": json.loads(r[14]) if r[14] else [],
        })

    conn.close()
    return contacts


def _rule_based_actions(contacts: list[dict]) -> list[dict]:
    """Generate actions using rule-based logic."""
    actions = []

    for c in contacts:
        name = c["name"]
        features = c["features"]

        # Rule 1: Critical decay → urgent reconnect
        if c["decay_status"] == "critical":
            # Find context for conversation resurrection
            context = ""
            events = c.get("important_events", [])
            followups = [e for e in events if e.get("needs_followup")]
            if followups:
                context = followups[0].get("followup_context", followups[0].get("event", ""))

            actions.append({
                "contact": name,
                "action_type": "reconnect",
                "urgency": "high",
                "title": f"Reconnect with {name}" + (f" — follow up on: {context}" if context else ""),
                "reasoning": f"Decay is critical. Normal rhythm: {features.get('rhythm_baseline_days', '?')} days, current gap: {features.get('current_gap_days', '?')} days.",
                "context": context,
                "style": c.get("communication_style", {}),
            })

        # Rule 2: Warning decay → gentle nudge
        elif c["decay_status"] == "warning":
            actions.append({
                "contact": name,
                "action_type": "check_in",
                "urgency": "medium",
                "title": f"Check in with {name} — rhythm is breaking",
                "reasoning": f"Gap ({features.get('current_gap_days', 0):.1f}d) exceeds normal rhythm ({features.get('rhythm_baseline_days', 0):.1f}d).",
                "context": "",
                "style": c.get("communication_style", {}),
            })

        # Rule 3: Unfollowed important events → urgent
        events = c.get("important_events", [])
        for event in events:
            if event.get("needs_followup"):
                actions.append({
                    "contact": name,
                    "action_type": "follow_up_event",
                    "urgency": "high",
                    "title": f"Follow up with {name}: {event.get('event', 'important event')}",
                    "reasoning": f"Important event detected that needs follow-up: {event.get('followup_context', '')}",
                    "context": event.get("followup_context", event.get("event", "")),
                    "style": c.get("communication_style", {}),
                })

        # Rule 4: Low reciprocity — user always initiates
        if c["reciprocity_score"] < 30 and features.get("initiation_ratio", 0.5) > 0.75:
            actions.append({
                "contact": name,
                "action_type": "insight",
                "urgency": "low",
                "title": f"Reciprocity imbalance with {name}",
                "reasoning": f"You initiate {features.get('initiation_ratio', 0):.0%} of conversations. Consider letting them reach out.",
                "context": "",
                "style": {},
            })

        # Rule 5: Ghosting risk > 50%
        if c["ghosting_risk"] > 50:
            actions.append({
                "contact": name,
                "action_type": "alert",
                "urgency": "medium",
                "title": f"Ghosting risk with {name}: {c['ghosting_risk']:.0f}%",
                "reasoning": "Multiple signals indicate this relationship may be fading. Consider a meaningful outreach.",
                "context": "",
                "style": c.get("communication_style", {}),
            })

    return actions


def _prioritize_actions(actions: list[dict], energy_budget: int) -> list[dict]:
    """Rank and select top actions within social energy budget."""
    urgency_order = {"high": 0, "medium": 1, "low": 2}
    actions.sort(key=lambda a: urgency_order.get(a["urgency"], 3))

    # Deduplicate per contact (keep highest urgency)
    seen = {}
    deduped = []
    for a in actions:
        key = (a["contact"], a["action_type"])
        if key not in seen:
            seen[key] = True
            deduped.append(a)

    # Cap at energy budget
    return deduped[:energy_budget]


def generate_decisions(energy_budget: int = DEFAULT_WEEKLY_ENERGY) -> list[dict]:
    """Main decision pipeline: analyze → decide → prioritize."""
    contacts = _load_all_data()
    actions = _rule_based_actions(contacts)
    prioritized = _prioritize_actions(actions, energy_budget)

    # Store actions in DB
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM actions WHERE status='pending'")

    for action in prioritized:
        c.execute("""
            INSERT INTO actions (contact, action_type, urgency, title, description, reasoning, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
        """, (
            action["contact"], action["action_type"], action["urgency"],
            action["title"], action.get("context", ""), action["reasoning"],
            datetime.now().isoformat(),
        ))

    conn.commit()
    conn.close()
    return prioritized
