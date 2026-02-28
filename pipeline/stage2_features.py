"""Stage 2: Feature Extraction — Pure Python/Pandas, NO LLM calls."""
import sqlite3
import json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from config import DB_PATH


def extract_features() -> dict:
    """Extract behavioral features for every contact. Returns summary stats."""
    conn = sqlite3.connect(DB_PATH)
    messages_df = pd.read_sql("SELECT * FROM messages WHERE contact != 'Unknown'", conn)
    messages_df["timestamp"] = pd.to_datetime(messages_df["timestamp"])

    contacts = messages_df["contact"].unique()
    results = {}

    for contact in contacts:
        df = messages_df[messages_df["contact"] == contact].sort_values("timestamp")
        user_msgs = df[df["is_user"] == 1]
        contact_msgs = df[df["is_user"] == 0]

        # --- Message frequency ---
        if len(df) < 2:
            avg_gap_hours = 999
            gaps = []
        else:
            gaps = df["timestamp"].diff().dropna().dt.total_seconds() / 3600
            avg_gap_hours = gaps.mean()

        # --- Conversation sessions (gap > 4 hours = new session) ---
        session_breaks = gaps[gaps > 4].index if len(gaps) > 0 else []
        n_sessions = len(session_breaks) + 1

        # --- Response times (user replies after contact messages) ---
        response_times = []
        df_sorted = df.sort_values("timestamp").reset_index(drop=True)
        for i in range(1, len(df_sorted)):
            if df_sorted.loc[i, "is_user"] == 1 and df_sorted.loc[i - 1, "is_user"] == 0:
                delta = (df_sorted.loc[i, "timestamp"] - df_sorted.loc[i - 1, "timestamp"]).total_seconds() / 60
                if delta < 1440:  # Within 24 hours
                    response_times.append(delta)

        # --- Initiation ratio ---
        # Who starts conversations (first message after a 4+ hour gap)
        user_initiations = 0
        contact_initiations = 0
        for i in range(len(df_sorted)):
            if i == 0 or (i > 0 and (df_sorted.loc[i, "timestamp"] - df_sorted.loc[i - 1, "timestamp"]).total_seconds() > 14400):
                if df_sorted.loc[i, "is_user"] == 1:
                    user_initiations += 1
                else:
                    contact_initiations += 1

        total_init = user_initiations + contact_initiations
        initiation_ratio = user_initiations / total_init if total_init > 0 else 0.5

        # --- Message length stats ---
        user_avg_len = user_msgs["message"].str.len().mean() if len(user_msgs) > 0 else 0
        contact_avg_len = contact_msgs["message"].str.len().mean() if len(contact_msgs) > 0 else 0

        # --- Emoji density ---
        import re
        emoji_pattern = re.compile(r"[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F900-\U0001F9FF\U00002702-\U000027B0❤️🎉🎂💪🔥😂😭]")
        total_emojis = sum(len(emoji_pattern.findall(m)) for m in df["message"])
        emoji_density = total_emojis / len(df) if len(df) > 0 else 0

        # --- Active hours distribution ---
        hour_dist = df["timestamp"].dt.hour.value_counts().to_dict()
        peak_hour = max(hour_dist, key=hour_dist.get) if hour_dist else 12

        # --- Conversation gaps for rhythm/decay detection ---
        session_starts = [df_sorted.loc[0, "timestamp"]]
        for i in range(1, len(df_sorted)):
            if (df_sorted.loc[i, "timestamp"] - df_sorted.loc[i - 1, "timestamp"]).total_seconds() > 14400:
                session_starts.append(df_sorted.loc[i, "timestamp"])

        session_gaps_days = []
        for i in range(1, len(session_starts)):
            gap_days = (session_starts[i] - session_starts[i - 1]).total_seconds() / 86400
            session_gaps_days.append(gap_days)

        # --- Rhythm baseline (rolling average of gaps) ---
        if len(session_gaps_days) >= 3:
            rhythm_baseline = np.mean(session_gaps_days)
            rhythm_std = np.std(session_gaps_days)
        else:
            rhythm_baseline = avg_gap_hours / 24
            rhythm_std = rhythm_baseline * 0.5

        # --- Current gap (days since last message) ---
        last_msg_time = df["timestamp"].max()
        current_gap = (datetime.now() - last_msg_time).total_seconds() / 86400

        # --- Half-life calculation ---
        # How quickly does engagement decay? Use exponential fit on gap durations
        if len(session_gaps_days) >= 3:
            sorted_gaps = sorted(session_gaps_days)
            median_gap = np.median(sorted_gaps)
            half_life = median_gap * 1.5  # Time until 50% decay
        else:
            half_life = rhythm_baseline * 2

        # --- Recency-weighted message count ---
        now = datetime.now()
        recency_weights = np.exp(-0.05 * (now - df["timestamp"]).dt.days)
        weighted_count = recency_weights.sum()

        # --- Recent response time trend (last 2 weeks vs before) ---
        two_weeks_ago = now - timedelta(days=14)
        recent_rts = []
        old_rts = []
        for i in range(1, len(df_sorted)):
            if df_sorted.loc[i, "is_user"] == 1 and df_sorted.loc[i - 1, "is_user"] == 0:
                delta = (df_sorted.loc[i, "timestamp"] - df_sorted.loc[i - 1, "timestamp"]).total_seconds() / 60
                if delta < 1440:
                    if df_sorted.loc[i, "timestamp"] > two_weeks_ago:
                        recent_rts.append(delta)
                    else:
                        old_rts.append(delta)

        rt_trend = "stable"
        if recent_rts and old_rts:
            recent_avg = np.mean(recent_rts)
            old_avg = np.mean(old_rts)
            if recent_avg > old_avg * 1.5:
                rt_trend = "increasing"
            elif recent_avg < old_avg * 0.7:
                rt_trend = "decreasing"

        features = {
            "total_messages": int(len(df)),
            "user_messages": int(len(user_msgs)),
            "contact_messages": int(len(contact_msgs)),
            "n_sessions": int(n_sessions),
            "avg_gap_hours": round(float(avg_gap_hours), 2),
            "avg_response_time_min": round(float(np.mean(response_times)), 2) if response_times else None,
            "median_response_time_min": round(float(np.median(response_times)), 2) if response_times else None,
            "response_time_trend": rt_trend,
            "initiation_ratio": round(float(initiation_ratio), 3),
            "user_initiations": int(user_initiations),
            "contact_initiations": int(contact_initiations),
            "user_avg_msg_length": round(float(user_avg_len), 1),
            "contact_avg_msg_length": round(float(contact_avg_len), 1),
            "emoji_density": round(float(emoji_density), 3),
            "peak_active_hour": int(peak_hour),
            "rhythm_baseline_days": round(float(rhythm_baseline), 2),
            "rhythm_std_days": round(float(rhythm_std), 2),
            "current_gap_days": round(float(current_gap), 2),
            "half_life_days": round(float(half_life), 2),
            "session_gaps_days": [round(g, 2) for g in session_gaps_days[-20:]],
            "weighted_message_count": round(float(weighted_count), 2),
            "first_seen": str(df["timestamp"].min()),
            "last_seen": str(df["timestamp"].max()),
        }

        results[contact] = features

        # Store in DB
        c = conn.cursor()
        c.execute(
            "INSERT OR REPLACE INTO features (contact, data) VALUES (?, ?)",
            (contact, json.dumps(features)),
        )

    conn.commit()
    conn.close()
    return results
