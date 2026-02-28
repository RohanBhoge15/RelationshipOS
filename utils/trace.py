"""Pipeline Trace — records per-contact, per-stage reasoning breadcrumbs."""
import sqlite3
import json
from datetime import datetime
from config import DB_PATH


def clear_traces():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM pipeline_trace")
    conn.commit()
    conn.close()


def add_trace(contact: str, stage: str, stage_order: int, detail: str, icon: str = ""):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO pipeline_trace (contact, stage, stage_order, icon, detail, created_at) VALUES (?,?,?,?,?,?)",
        (contact, stage, stage_order, icon, detail, datetime.now().isoformat()),
    )
    conn.commit()
    conn.close()


def get_traces(contact: str) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT stage, stage_order, icon, detail FROM pipeline_trace WHERE contact=? ORDER BY stage_order, id",
        (contact,),
    ).fetchall()
    conn.close()
    return [{"stage": r[0], "order": r[1], "icon": r[2], "detail": r[3]} for r in rows]


def get_action_traces(action_id: int) -> list[dict]:
    """Get traces for the contact associated with an action."""
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT contact FROM actions WHERE id=?", (action_id,)).fetchone()
    conn.close()
    if not row:
        return []
    return get_traces(row[0])


def build_traces_after_pipeline():
    """Build comprehensive traces by reading final DB state for all contacts.
    Called once after the full pipeline completes."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM pipeline_trace")

    contacts = [r[0] for r in conn.execute("SELECT name FROM contacts").fetchall()]
    now = datetime.now().isoformat()

    for contact in contacts:
        traces = []

        # --- Stage 1: Ingestion ---
        row = conn.execute(
            "SELECT total_messages, first_seen, last_seen FROM contacts WHERE name=?", (contact,)
        ).fetchone()
        if row:
            traces.append((contact, "Ingestion", 1, "📥",
                           f"Parsed {row[0]} messages with {contact} (from {row[1][:10]} to {row[2][:10]})"))

        # --- Stage 2: Features ---
        feat_row = conn.execute("SELECT data FROM features WHERE contact=?", (contact,)).fetchone()
        if feat_row:
            f = json.loads(feat_row[0])
            details = []
            # Response time trend
            rt = f.get("avg_response_time_min")
            trend = f.get("response_time_trend", "stable")
            if rt is not None:
                details.append(f"Avg response time: {rt:.0f}min (trend: {trend})")
            # Initiation ratio
            ratio = f.get("initiation_ratio", 0.5)
            if ratio > 0.7:
                details.append(f"You initiate {ratio:.0%} of conversations (imbalance)")
            elif ratio < 0.3:
                details.append(f"They initiate {1-ratio:.0%} of conversations")
            else:
                details.append(f"Initiation balance: {ratio:.0%} you / {1-ratio:.0%} them")
            # Rhythm
            details.append(f"Natural rhythm: every {f.get('rhythm_baseline_days', '?')} days (current gap: {f.get('current_gap_days', '?')} days)")
            # Half-life
            details.append(f"Relationship half-life: {f.get('half_life_days', '?')} days")

            for d in details:
                traces.append((contact, "Feature Extraction", 2, "🔬", d))

        # --- Stage 3: Behavioral ---
        behav_row = conn.execute(
            "SELECT topics, important_events, communication_style, emotional_trajectory FROM behavioral_analysis WHERE contact=?",
            (contact,),
        ).fetchone()
        if behav_row:
            topics = json.loads(behav_row[0]) if behav_row[0] else []
            events = json.loads(behav_row[1]) if behav_row[1] else []
            style = json.loads(behav_row[2]) if behav_row[2] else {}
            trajectory = behav_row[3] or "unknown"

            if topics:
                traces.append((contact, "Behavioral Analysis", 3, "🧠",
                               f"Key topics: {', '.join(topics[:5])}"))
            for ev in events:
                fu = " ⚠️ NEEDS FOLLOW-UP" if ev.get("needs_followup") else ""
                traces.append((contact, "Behavioral Analysis", 3, "📌",
                               f"Detected event: \"{ev.get('event', '?')}\"{fu}"))
            if style:
                traces.append((contact, "Behavioral Analysis", 3, "🎭",
                               f"Communication style: {style.get('formality', '?')}, depth={style.get('avg_depth', '?')}, humor={style.get('humor_level', '?')}"))
            traces.append((contact, "Behavioral Analysis", 3, "📈",
                           f"Emotional trajectory: {trajectory}"))

        # --- Stage 4: Scoring ---
        score_row = conn.execute(
            "SELECT health_score, rhythm_score, reciprocity_score, sentiment_trend, response_velocity, depth_score, event_awareness, recency_score, decay_status, ghosting_risk FROM scores WHERE contact=?",
            (contact,),
        ).fetchone()
        if score_row:
            health = score_row[0]
            sub_names = ["rhythm", "reciprocity", "sentiment", "response_speed", "depth", "event_awareness", "recency"]
            sub_vals = list(score_row[1:8])
            decay = score_row[8]
            ghost = score_row[9]

            # Find weakest sub-score
            min_idx = sub_vals.index(min(sub_vals))
            weakest = sub_names[min_idx]

            traces.append((contact, "Scoring Engine", 4, "📊",
                           f"Health Score: {health:.0f}/100 (decay: {decay})"))
            traces.append((contact, "Scoring Engine", 4, "⚖️",
                           f"Sub-scores: " + ", ".join(f"{n}={v:.0f}" for n, v in zip(sub_names, sub_vals))))
            traces.append((contact, "Scoring Engine", 4, "⚠️",
                           f"Weakest factor: {weakest} ({sub_vals[min_idx]:.0f}/100)"))
            if ghost > 40:
                traces.append((contact, "Scoring Engine", 4, "👻",
                               f"Ghosting risk: {ghost:.0f}%"))

        # --- Stage 5 & 6: Decision + Action ---
        action_rows = conn.execute(
            "SELECT action_type, urgency, title, reasoning, draft_message FROM actions WHERE contact=?",
            (contact,),
        ).fetchall()
        for ar in action_rows:
            urgency_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(ar[1], "⚪")
            traces.append((contact, "Decision Engine", 5, urgency_icon,
                           f"Action: {ar[1].upper()} — {ar[0]} → \"{ar[2]}\""))
            traces.append((contact, "Decision Engine", 5, "💭",
                           f"Reasoning: {ar[3]}"))
            if ar[4]:
                style_note = ""
                if style:
                    style_note = f" (matched {style.get('formality', 'casual')} style)"
                traces.append((contact, "Action Execution", 6, "✉️",
                               f"Drafted message{style_note}: \"{ar[4][:120]}{'...' if len(ar[4] or '') > 120 else ''}\""))

        # Insert all traces
        for t in traces:
            conn.execute(
                "INSERT INTO pipeline_trace (contact, stage, stage_order, icon, detail, created_at) VALUES (?,?,?,?,?,?)",
                (*t, now),
            )

    conn.commit()
    conn.close()
