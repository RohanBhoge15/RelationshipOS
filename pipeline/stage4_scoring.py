"""Stage 4: Relationship Scoring Engine — Algorithmic + LLM reasoning."""
import sqlite3
import json
import numpy as np
from datetime import datetime
from config import DB_PATH, SCORING_WEIGHTS, DECAY_THRESHOLDS
from utils.llm_router import route_llm


def _rhythm_score(features: dict) -> float:
    """How well does current interaction match the established rhythm?"""
    baseline = features.get("rhythm_baseline_days", 7)
    std = features.get("rhythm_std_days", baseline * 0.5)
    current_gap = features.get("current_gap_days", 0)

    if std == 0:
        std = baseline * 0.3

    # Z-score: how many standard deviations is current gap from baseline
    z = (current_gap - baseline) / std if std > 0 else 0

    # Convert to 0-100 score (higher = healthier)
    if z <= 0:
        return 100.0  # Talking MORE than usual
    elif z <= 1:
        return max(0, 100 - (z * 30))
    elif z <= 2:
        return max(0, 70 - ((z - 1) * 40))
    else:
        return max(0, 30 - ((z - 2) * 30))


def _reciprocity_score(features: dict) -> float:
    """How balanced is the conversation effort?"""
    ratio = features.get("initiation_ratio", 0.5)
    # Perfect balance = 0.5, worst = 0 or 1
    return 100 * (1 - 2 * abs(ratio - 0.5))


def _sentiment_trend_score(sentiment_history: list) -> float:
    """Is sentiment improving, stable, or declining?"""
    if len(sentiment_history) < 2:
        return 70.0  # Neutral default

    values = [w["avg_sentiment"] for w in sentiment_history]
    # Weighted toward recent
    recent = values[-3:] if len(values) >= 3 else values
    older = values[:-3] if len(values) > 3 else values[:1]

    recent_avg = np.mean(recent)
    older_avg = np.mean(older)

    # Map sentiment (-1 to 1) to score
    base = (recent_avg + 1) * 50  # 0-100
    trend_bonus = (recent_avg - older_avg) * 30  # Reward improvement

    return max(0, min(100, base + trend_bonus))


def _response_velocity_score(features: dict) -> float:
    """Are response times healthy and stable?"""
    avg_rt = features.get("avg_response_time_min")
    trend = features.get("response_time_trend", "stable")

    if avg_rt is None:
        return 50.0

    # Base score from absolute response time
    if avg_rt <= 5:
        base = 100
    elif avg_rt <= 30:
        base = 90
    elif avg_rt <= 120:
        base = 70
    elif avg_rt <= 480:
        base = 50
    else:
        base = 30

    # Adjust for trend
    if trend == "increasing":
        base -= 20
    elif trend == "decreasing":
        base += 10

    return max(0, min(100, base))


def _depth_score_from_features(features: dict) -> float:
    """Estimate conversation depth from message lengths and patterns."""
    user_len = features.get("user_avg_msg_length", 0)
    contact_len = features.get("contact_avg_msg_length", 0)
    avg_len = (user_len + contact_len) / 2

    if avg_len >= 80:
        return 90
    elif avg_len >= 40:
        return 70
    elif avg_len >= 20:
        return 50
    else:
        return 30


def _recency_score(features: dict) -> float:
    """Exponential decay based on days since last message vs half-life."""
    current_gap = features.get("current_gap_days", 0)
    half_life = features.get("half_life_days", 7)

    if half_life <= 0:
        half_life = 7

    # Exponential decay
    score = 100 * np.exp(-0.693 * current_gap / half_life)
    return max(0, min(100, score))


def _event_awareness_score(behavioral: dict) -> float:
    """Score based on whether important events were followed up on."""
    events = behavioral.get("important_events", [])
    if not events:
        return 70.0  # No events = neutral

    needs_followup = [e for e in events if e.get("needs_followup", False)]
    if not needs_followup:
        return 85.0

    # Penalize for each unfollowed event
    penalty = len(needs_followup) * 15
    return max(0, 100 - penalty)


def _decay_status(features: dict) -> str:
    """Classify decay status based on rhythm deviation."""
    baseline = features.get("rhythm_baseline_days", 7)
    std = features.get("rhythm_std_days", baseline * 0.5)
    current_gap = features.get("current_gap_days", 0)

    if std == 0:
        std = baseline * 0.3

    z = (current_gap - baseline) / std if std > 0 else 0

    if z >= DECAY_THRESHOLDS["critical"]:
        return "critical"
    elif z >= DECAY_THRESHOLDS["warning"]:
        return "warning"
    elif z >= DECAY_THRESHOLDS["healthy"]:
        return "mild_decay"
    else:
        return "healthy"


def _ghosting_risk(features: dict) -> float:
    """Predict probability of being ghosted based on multiple signals."""
    signals = []

    # Signal 1: Reciprocity imbalance
    ratio = features.get("initiation_ratio", 0.5)
    if ratio > 0.8:  # User initiates 80%+
        signals.append(0.7)
    elif ratio > 0.65:
        signals.append(0.4)
    else:
        signals.append(0.1)

    # Signal 2: Response time trend
    if features.get("response_time_trend") == "increasing":
        signals.append(0.6)
    else:
        signals.append(0.1)

    # Signal 3: Current gap vs baseline
    baseline = features.get("rhythm_baseline_days", 7)
    current = features.get("current_gap_days", 0)
    gap_ratio = current / baseline if baseline > 0 else 0
    signals.append(min(1.0, gap_ratio * 0.3))

    return round(np.mean(signals) * 100, 1)


def score_all_contacts() -> dict:
    """Compute health scores for all contacts."""
    conn = sqlite3.connect(DB_PATH)

    # Load features
    features_rows = conn.execute("SELECT contact, data FROM features").fetchall()
    # Load behavioral analysis
    behavioral_rows = conn.execute(
        "SELECT contact, sentiment_history, important_events FROM behavioral_analysis"
    ).fetchall()

    features_map = {r[0]: json.loads(r[1]) for r in features_rows}
    behavioral_map = {}
    for r in behavioral_rows:
        behavioral_map[r[0]] = {
            "sentiment_history": json.loads(r[1]) if r[1] else [],
            "important_events": json.loads(r[2]) if r[2] else [],
        }

    results = {}
    for contact, features in features_map.items():
        behavioral = behavioral_map.get(contact, {})
        sentiment_hist = behavioral.get("sentiment_history", [])

        sub_scores = {
            "rhythm": _rhythm_score(features),
            "reciprocity": _reciprocity_score(features),
            "sentiment_trend": _sentiment_trend_score(sentiment_hist),
            "response_velocity": _response_velocity_score(features),
            "depth": _depth_score_from_features(features),
            "event_awareness": _event_awareness_score(behavioral),
            "recency": _recency_score(features),
        }

        # Weighted composite
        health_score = sum(
            sub_scores[k] * SCORING_WEIGHTS[k] for k in SCORING_WEIGHTS
        )
        health_score = round(max(0, min(100, health_score)), 1)

        decay = _decay_status(features)
        ghost_risk = _ghosting_risk(features)

        # LLM explanation
        explanation = _generate_explanation(contact, health_score, sub_scores, features, decay)

        result = {
            "health_score": health_score,
            "sub_scores": sub_scores,
            "decay_status": decay,
            "half_life_days": features.get("half_life_days", 7),
            "ghosting_risk": ghost_risk,
            "explanation": explanation,
        }

        # Store in DB
        c = conn.cursor()
        c.execute("""
            INSERT OR REPLACE INTO scores
            (contact, health_score, rhythm_score, reciprocity_score, sentiment_trend,
             response_velocity, depth_score, event_awareness, recency_score,
             decay_status, half_life_days, ghosting_risk, explanation, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            contact, health_score,
            sub_scores["rhythm"], sub_scores["reciprocity"], sub_scores["sentiment_trend"],
            sub_scores["response_velocity"], sub_scores["depth"], sub_scores["event_awareness"],
            sub_scores["recency"], decay, features.get("half_life_days", 7),
            ghost_risk, explanation, datetime.now().isoformat(),
        ))

        results[contact] = result

    conn.commit()
    conn.close()
    return results


def _generate_explanation(contact: str, health: float, subs: dict, features: dict, decay: str) -> str:
    """Generate natural language explanation of the score."""
    prompt = f"""You are a relationship analyst. Explain this relationship health score concisely (2-3 sentences).

Contact: {contact}
Health Score: {health}/100
Decay Status: {decay}
Sub-scores: Rhythm={subs['rhythm']:.0f}, Reciprocity={subs['reciprocity']:.0f}, Sentiment={subs['sentiment_trend']:.0f}, Response Speed={subs['response_velocity']:.0f}, Depth={subs['depth']:.0f}, Event Awareness={subs['event_awareness']:.0f}, Recency={subs['recency']:.0f}
Current gap: {features.get('current_gap_days', 0):.1f} days (normal rhythm: every {features.get('rhythm_baseline_days', 0):.1f} days)
Initiation ratio (user): {features.get('initiation_ratio', 0.5):.0%}

Write a brief, direct explanation of why this score is what it is. Focus on the most significant factors. Be specific, not generic."""

    try:
        return route_llm(prompt, task_type="fast_classification",
                        system="Be concise. 2-3 sentences max. No preamble.")
    except Exception:
        # Fallback: algorithmic explanation
        worst = min(subs, key=subs.get)
        return f"Score is {health:.0f}/100. Biggest concern: {worst} ({subs[worst]:.0f}/100). Gap is {features.get('current_gap_days', 0):.1f} days vs normal {features.get('rhythm_baseline_days', 0):.1f} days."
