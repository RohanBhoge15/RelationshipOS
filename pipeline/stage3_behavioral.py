"""Stage 3: Behavioral Analysis — LLM-powered sentiment, topics, events, style profiling."""
import sqlite3
import json
import pandas as pd
from datetime import datetime, timedelta
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from config import DB_PATH
from utils.llm_router import route_llm_json

vader = SentimentIntensityAnalyzer()


def _get_recent_messages(contact: str, days: int = 90) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    df = pd.read_sql(
        "SELECT timestamp, sender, message, is_user FROM messages WHERE contact=? AND timestamp>? ORDER BY timestamp",
        conn, params=(contact, cutoff),
    )
    conn.close()
    return df.to_dict("records")


def _vader_sentiment_windows(messages: list[dict], window_days: int = 7) -> list[dict]:
    """Compute VADER sentiment in rolling time windows."""
    if not messages:
        return []
    df = pd.DataFrame(messages)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["compound"] = df["message"].apply(lambda m: vader.polarity_scores(m)["compound"])

    windows = []
    start = df["timestamp"].min()
    end = df["timestamp"].max()
    current = start
    while current <= end:
        window_end = current + timedelta(days=window_days)
        window_df = df[(df["timestamp"] >= current) & (df["timestamp"] < window_end)]
        if len(window_df) > 0:
            windows.append({
                "start": current.isoformat(),
                "end": window_end.isoformat(),
                "avg_sentiment": round(float(window_df["compound"].mean()), 3),
                "n_messages": int(len(window_df)),
            })
        current = window_end

    return windows


def _llm_analyze_contact(contact: str, messages: list[dict]) -> dict:
    """Use LLM for deep behavioral analysis."""
    # Sample messages to fit in context
    sample = messages[-60:] if len(messages) > 60 else messages
    chat_text = "\n".join(
        f"[{m['timestamp'][:10]}] {'You' if m['is_user'] else contact}: {m['message']}"
        for m in sample
    )

    prompt = f"""Analyze this conversation between the user and "{contact}". Return JSON only.

CONVERSATION:
{chat_text}

Return this exact JSON structure:
{{
    "topics": ["list of main discussion topics"],
    "important_events": [
        {{"event": "description", "date": "YYYY-MM-DD", "needs_followup": true/false, "followup_context": "what to ask about"}}
    ],
    "communication_style": {{
        "formality": "casual/semi-formal/formal",
        "avg_depth": "surface/moderate/deep",
        "humor_level": "low/medium/high",
        "emoji_style": "none/light/heavy",
        "typical_topics": ["list"],
        "who_drives_conversation": "user/contact/balanced"
    }},
    "emotional_trajectory": "improving/stable/declining/volatile",
    "context_memory": [
        {{"fact": "something important to remember", "source_date": "YYYY-MM-DD"}}
    ],
    "relationship_type": "close_friend/friend/family/colleague/acquaintance"
}}"""

    result = route_llm_json(prompt, task_type="heavy_analysis",
                            system="You are a relationship analyst. Return valid JSON only, no markdown.")
    return result


def analyze_all_contacts() -> dict:
    """Run behavioral analysis on all contacts."""
    conn = sqlite3.connect(DB_PATH)
    contacts = pd.read_sql("SELECT name FROM contacts", conn)["name"].tolist()
    conn.close()

    results = {}
    for contact in contacts:
        messages = _get_recent_messages(contact)
        if not messages:
            continue

        # VADER sentiment windows (no LLM needed)
        sentiment_history = _vader_sentiment_windows(messages)

        # LLM deep analysis
        llm_analysis = _llm_analyze_contact(contact, messages)

        result = {
            "sentiment_history": sentiment_history,
            "topics": llm_analysis.get("topics", []),
            "important_events": llm_analysis.get("important_events", []),
            "communication_style": llm_analysis.get("communication_style", {}),
            "emotional_trajectory": llm_analysis.get("emotional_trajectory", "unknown"),
            "context_memory": llm_analysis.get("context_memory", []),
            "relationship_type": llm_analysis.get("relationship_type", "unknown"),
        }

        # Store in DB
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""
            INSERT OR REPLACE INTO behavioral_analysis
            (contact, sentiment_history, topics, important_events, communication_style, emotional_trajectory, context_memory)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            contact,
            json.dumps(result["sentiment_history"]),
            json.dumps(result["topics"]),
            json.dumps(result["important_events"]),
            json.dumps(result["communication_style"]),
            result["emotional_trajectory"],
            json.dumps(result["context_memory"]),
        ))
        conn.commit()
        conn.close()

        results[contact] = result

    return results
