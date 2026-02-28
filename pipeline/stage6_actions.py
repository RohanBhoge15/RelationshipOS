"""Stage 6: Action Execution — Generate personalized drafts, reminders, digests."""
import sqlite3
import json
from datetime import datetime
from config import DB_PATH
from utils.llm_router import route_llm, route_llm_json


def _get_pending_actions() -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("""
        SELECT a.id, a.contact, a.action_type, a.urgency, a.title, a.description, a.reasoning,
               b.communication_style, b.context_memory, b.topics
        FROM actions a
        LEFT JOIN behavioral_analysis b ON a.contact = b.contact
        WHERE a.status = 'pending'
        ORDER BY CASE a.urgency WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END
    """).fetchall()
    conn.close()

    return [{
        "id": r[0], "contact": r[1], "action_type": r[2], "urgency": r[3],
        "title": r[4], "context": r[5], "reasoning": r[6],
        "style": json.loads(r[7]) if r[7] else {},
        "memory": json.loads(r[8]) if r[8] else [],
        "topics": json.loads(r[9]) if r[9] else [],
    } for r in rows]


def _draft_message(action: dict) -> str:
    """Generate a personalized message draft matching the contact's communication style."""
    style = action.get("style", {})
    memory = action.get("memory", [])
    topics = action.get("topics", [])

    style_desc = ""
    if style:
        style_desc = f"""
Communication style to match:
- Formality: {style.get('formality', 'casual')}
- Depth: {style.get('avg_depth', 'moderate')}
- Humor: {style.get('humor_level', 'medium')}
- Emoji usage: {style.get('emoji_style', 'light')}"""

    context_facts = ""
    if memory:
        facts = [m.get("fact", "") for m in memory[:5]]
        context_facts = f"\nContext you can reference: {'; '.join(facts)}"

    prompt = f"""Draft a short, natural message from the user to {action['contact']}.

Action type: {action['action_type']}
Reason: {action['reasoning']}
Specific context: {action.get('context', 'general check-in')}
{style_desc}
{context_facts}
Recent topics: {', '.join(topics[:5]) if topics else 'general'}

Rules:
- Sound natural and human, NOT like an AI wrote it
- Match the communication style above
- Keep it short (1-3 sentences)
- If there's a specific event to follow up on, reference it naturally
- Don't be overly formal or stiff
- Return ONLY the message text, nothing else"""

    try:
        return route_llm(prompt, task_type="message_drafting",
                        system="You write casual, natural messages between friends. Return only the message text.")
    except Exception:
        # Fallback drafts
        if action["action_type"] == "reconnect":
            return f"Hey! Been a while — how have you been? {action.get('context', '')}"
        elif action["action_type"] == "follow_up_event":
            return f"Hey, been thinking about you — how did {action.get('context', 'everything')} go?"
        else:
            return f"Hey {action['contact']}! How's everything going?"


def execute_actions() -> list[dict]:
    """Generate drafts for all pending actions."""
    actions = _get_pending_actions()
    results = []

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    for action in actions:
        draft = _draft_message(action)

        c.execute(
            "UPDATE actions SET draft_message = ? WHERE id = ?",
            (draft, action["id"]),
        )

        results.append({
            "id": action["id"],
            "contact": action["contact"],
            "action_type": action["action_type"],
            "urgency": action["urgency"],
            "title": action["title"],
            "reasoning": action["reasoning"],
            "draft_message": draft,
        })

    conn.commit()
    conn.close()
    return results


def generate_weekly_digest() -> str:
    """Generate a weekly relationship digest."""
    conn = sqlite3.connect(DB_PATH)

    scores = conn.execute(
        "SELECT contact, health_score, decay_status, ghosting_risk, explanation FROM scores ORDER BY health_score ASC"
    ).fetchall()

    actions = conn.execute(
        "SELECT contact, urgency, title FROM actions WHERE status='pending' ORDER BY urgency"
    ).fetchall()

    conn.close()

    scores_text = "\n".join(
        f"- {r[0]}: {r[1]}/100 ({r[2]}) — {r[4][:80]}" for r in scores
    )
    actions_text = "\n".join(
        f"- [{r[1].upper()}] {r[2]}" for r in actions
    )

    prompt = f"""Generate a concise weekly relationship digest from this data.

RELATIONSHIP SCORES:
{scores_text}

PENDING ACTIONS:
{actions_text}

Format as a brief, friendly weekly summary with sections:
1. 🔴 Relationships Needing Attention (critical/warning)
2. 🟢 Healthy Relationships
3. 📋 This Week's Action Plan (top 3-5 actions)
4. 💡 Key Insight (one interesting pattern)

Keep it concise and actionable. Use natural language, not robot speak."""

    try:
        return route_llm(prompt, task_type="heavy_analysis",
                        system="You write concise, friendly weekly digests. Be direct and actionable.")
    except Exception:
        return f"Weekly Digest\n\nRelationships: {len(scores)} tracked\nActions pending: {len(actions)}\n\nCheck the dashboard for details."
