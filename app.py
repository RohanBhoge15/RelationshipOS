"""RelationshipOS — AI-Powered Relationship Intelligence Dashboard."""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sqlite3
import json
import tempfile
from datetime import datetime

from config import DB_PATH
from pipeline.orchestrator import RelationshipPipeline
from pipeline.stage7_feedback import record_feedback, get_feedback_stats
from pipeline.stage6_actions import generate_weekly_digest
from utils.trace import get_traces, get_action_traces

# --- Page Config ---
st.set_page_config(
    page_title="RelationshipOS",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Custom CSS ---
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 800;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #888;
        margin-top: -10px;
        margin-bottom: 30px;
    }
    .metric-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border-radius: 16px;
        padding: 20px;
        border: 1px solid #333;
    }
    .urgency-high { color: #ff4444; font-weight: bold; }
    .urgency-medium { color: #ffaa00; font-weight: bold; }
    .urgency-low { color: #44bb44; }
    .score-critical { color: #ff4444; }
    .score-warning { color: #ffaa00; }
    .score-healthy { color: #44bb44; }
    .pipeline-stage {
        padding: 8px 16px;
        border-radius: 8px;
        margin: 4px 0;
        font-family: monospace;
    }
    .stage-done { background: #1a3a1a; border-left: 4px solid #44bb44; }
    .stage-running { background: #3a3a1a; border-left: 4px solid #ffaa00; }
    .stage-error { background: #3a1a1a; border-left: 4px solid #ff4444; }
</style>
""", unsafe_allow_html=True)


def db_exists():
    return os.path.exists(DB_PATH)


def load_scores():
    if not db_exists():
        return pd.DataFrame()
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM scores", conn)
    conn.close()
    return df


def load_actions():
    if not db_exists():
        return pd.DataFrame()
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM actions ORDER BY CASE urgency WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END", conn)
    conn.close()
    return df


def load_features():
    if not db_exists():
        return {}
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT contact, data FROM features").fetchall()
    conn.close()
    return {r[0]: json.loads(r[1]) for r in rows}


def load_behavioral():
    if not db_exists():
        return {}
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT * FROM behavioral_analysis").fetchall()
    conn.close()
    result = {}
    for r in rows:
        result[r[0]] = {
            "sentiment_history": json.loads(r[1]) if r[1] else [],
            "topics": json.loads(r[2]) if r[2] else [],
            "important_events": json.loads(r[3]) if r[3] else [],
            "communication_style": json.loads(r[4]) if r[4] else {},
            "emotional_trajectory": r[5],
            "context_memory": json.loads(r[6]) if r[6] else [],
        }
    return result


# --- Sidebar ---
with st.sidebar:
    st.markdown('<p class="main-header">RelationshipOS</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">AI Relationship Intelligence</p>', unsafe_allow_html=True)
    st.divider()

    page = st.radio(
        "Navigate",
        ["Upload & Ingest", "Dashboard", "Action Queue", "Pipeline Trace", "Weekly Digest", "Insights & Patterns"],
        index=0 if not db_exists() else 1,
    )

    st.divider()
    energy = st.slider("Weekly Social Energy Budget", 3, 15, 7,
                       help="How many meaningful interactions can you handle this week?")

    if db_exists():
        st.divider()
        stats = get_feedback_stats()
        if stats["total_feedback"] > 0:
            st.metric("Actions Reviewed", stats["total_feedback"])
            st.metric("Acceptance Rate", f"{stats['acceptance_rate']}%")

    st.divider()
    st.caption("Built for AI & Automation Hackathon")
    st.caption("Pipeline: 7 autonomous stages")


# ==================== PAGE 1: UPLOAD & INGEST ====================
if page == "Upload & Ingest":
    st.markdown("## Upload & Process Chat Data")
    st.markdown("Upload your WhatsApp/Telegram chat export, or use our synthetic demo data.")

    col1, col2 = st.columns(2)

    with col1:
        uploaded = st.file_uploader("Upload chat export (.txt)", type=["txt"])

    with col2:
        st.markdown("**Or use demo data:**")
        use_demo = st.button("Generate Synthetic Demo Data", type="primary", use_container_width=True)

    if use_demo or uploaded:
        if use_demo:
            from data.generate_synthetic import generate_chat_log
            demo_path = os.path.join(os.path.dirname(__file__), "data", "sample_chat.txt")
            generate_chat_log(output_path=demo_path)
            file_path = demo_path
            st.success("Synthetic data generated with 10 contacts over 90 days!")
        else:
            # Save uploaded file
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt")
            tmp.write(uploaded.getvalue())
            tmp.close()
            file_path = tmp.name

        st.divider()
        st.markdown("### Running Pipeline")

        # Progress tracking
        progress_bar = st.progress(0)
        stage_status = st.empty()
        stage_log = []

        stage_names = [
            "Stage 1: Data Ingestion",
            "Stage 2: Feature Extraction",
            "Stage 3: Behavioral Analysis",
            "Stage 4: Relationship Scoring",
            "Stage 5: Decision Engine",
            "Stage 6: Action Execution",
            "Stage 7: Feedback Loop",
        ]

        def progress_callback(stage, status, duration=0, error=None):
            idx = next((i for i, s in enumerate(stage_names) if s == stage), -1)
            if idx < 0:
                # Internal stage (e.g. Trace Builder) — just log it
                if status == "done":
                    stage_log.append(f"✅ {stage} ({duration:.1f}s)")
                elif status == "error":
                    stage_log.append(f"❌ {stage} — {error}")
                stage_status.markdown("\n\n".join(stage_log))
                return
            if status == "running":
                progress_bar.progress((idx) / 7)
                stage_log.append(f"⏳ {stage}...")
            elif status == "done":
                progress_bar.progress((idx + 1) / 7)
                stage_log.append(f"✅ {stage} ({duration:.1f}s)")
            elif status == "error":
                stage_log.append(f"❌ {stage} — {error}")
            elif status == "ready":
                progress_bar.progress(1.0)
                stage_log.append(f"🔄 {stage} — awaiting user interaction")

            stage_status.markdown("\n\n".join(stage_log))

        pipeline = RelationshipPipeline(progress_callback=progress_callback)

        with st.spinner("Running autonomous pipeline..."):
            state = pipeline.run(file_path, energy_budget=energy)

        if state.status == "completed":
            st.balloons()
            st.success(f"Pipeline completed in {sum(state.stage_timings.values()):.1f}s across 7 stages!")

            # Show summary
            col1, col2, col3 = st.columns(3)
            scores_df = load_scores()
            if not scores_df.empty:
                col1.metric("Contacts Analyzed", len(scores_df))
                col2.metric("Avg Health Score", f"{scores_df['health_score'].mean():.0f}/100")
                critical = len(scores_df[scores_df["decay_status"] == "critical"])
                col3.metric("Needing Attention", critical, delta=f"-{critical}" if critical else "0")

            st.info("Navigate to **Dashboard** to explore your relationships!")
        else:
            st.error(f"Pipeline failed. Errors: {', '.join(state.errors)}")


# ==================== PAGE 2: DASHBOARD ====================
elif page == "Dashboard":
    st.markdown("## Relationship Dashboard")

    scores_df = load_scores()
    if scores_df.empty:
        st.warning("No data yet. Go to **Upload & Ingest** first.")
        st.stop()

    features = load_features()
    behavioral = load_behavioral()

    # --- Top metrics ---
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Contacts", len(scores_df))
    col2.metric("Avg Health", f"{scores_df['health_score'].mean():.0f}")
    critical = len(scores_df[scores_df['decay_status'] == 'critical'])
    warning = len(scores_df[scores_df['decay_status'] == 'warning'])
    col3.metric("Critical", critical)
    col4.metric("At Risk", warning)

    st.divider()

    # --- Network Graph ---
    st.markdown("### Relationship Network")

    from pyvis.network import Network
    import streamlit.components.v1 as components

    net = Network(height="500px", width="100%", bgcolor="#0e1117", font_color="white")
    net.barnes_hut(gravity=-3000, central_gravity=0.3, spring_length=200)

    # Add user node
    net.add_node("You", label="You", color="#667eea", size=40, font={"size": 20})

    for _, row in scores_df.iterrows():
        contact = row["contact"]
        health = row["health_score"]
        decay = row["decay_status"]

        # Color based on health
        if health >= 70:
            color = "#44bb44"
        elif health >= 40:
            color = "#ffaa00"
        else:
            color = "#ff4444"

        # Size based on message count
        feat = features.get(contact, {})
        size = min(35, max(15, feat.get("total_messages", 10) / 5))

        title = f"{contact}\nHealth: {health:.0f}/100\nDecay: {decay}\nHalf-life: {row['half_life_days']:.0f}d"
        net.add_node(contact, label=contact, color=color, size=size, title=title)

        # Edge thickness based on health
        width = max(1, health / 25)
        net.add_edge("You", contact, width=width, color=color)

    # Save and display
    graph_path = os.path.join(tempfile.gettempdir(), "relationship_graph.html")
    net.save_graph(graph_path)
    with open(graph_path, "r", encoding="utf-8") as f:
        graph_html = f.read()
    components.html(graph_html, height=520)

    # Legend
    st.markdown(
        '<div style="display:flex; gap:30px; justify-content:center; padding:8px 0;">'
        '<span style="color:#44bb44; font-weight:bold;">&#x1F7E2; Healthy (70+)</span>'
        '<span style="color:#ffaa00; font-weight:bold;">&#x1F7E1; At Risk (40-70)</span>'
        '<span style="color:#ff4444; font-weight:bold;">&#x1F534; Critical (&lt;40)</span>'
        '<span style="color:#667eea; font-weight:bold;">&#x1F535; You</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.divider()

    # --- Sortable Table ---
    st.markdown("### All Relationships")

    display_df = scores_df[["contact", "health_score", "decay_status", "half_life_days", "ghosting_risk"]].copy()
    display_df.columns = ["Contact", "Health Score", "Status", "Half-Life (days)", "Ghost Risk %"]
    display_df["Trend"] = display_df["Status"].map({
        "healthy": "🟢", "mild_decay": "🟡", "warning": "🟠", "critical": "🔴"
    })
    display_df = display_df.sort_values("Health Score")

    st.dataframe(
        display_df[["Contact", "Health Score", "Trend", "Status", "Half-Life (days)", "Ghost Risk %"]],
        use_container_width=True,
        hide_index=True,
    )

    st.divider()

    # --- Contact Detail View ---
    st.markdown("### Contact Deep Dive")
    selected = st.selectbox("Select contact", scores_df["contact"].tolist())

    if selected:
        row = scores_df[scores_df["contact"] == selected].iloc[0]
        feat = features.get(selected, {})
        behav = behavioral.get(selected, {})

        col1, col2, col3 = st.columns(3)
        col1.metric("Health Score", f"{row['health_score']:.0f}/100")
        col2.metric("Half-Life", f"{row['half_life_days']:.0f} days")
        col3.metric("Ghosting Risk", f"{row['ghosting_risk']:.0f}%")

        # Sub-scores radar chart
        categories = ["Rhythm", "Reciprocity", "Sentiment", "Response Speed", "Depth", "Events", "Recency"]
        values = [
            row["rhythm_score"], row["reciprocity_score"], row["sentiment_trend"],
            row["response_velocity"], row["depth_score"], row["event_awareness"], row["recency_score"],
        ]

        fig = go.Figure(data=go.Scatterpolar(
            r=values + [values[0]],
            theta=categories + [categories[0]],
            fill="toself",
            fillcolor="rgba(102, 126, 234, 0.3)",
            line=dict(color="#667eea"),
        ))
        fig.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            showlegend=False,
            height=400,
            margin=dict(l=60, r=60, t=40, b=40),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
        )
        st.plotly_chart(fig, use_container_width=True)

        # LLM Explanation
        st.markdown("**AI Analysis:**")
        st.info(row.get("explanation", "No explanation available."))

        # Sentiment over time
        sentiment_hist = behav.get("sentiment_history", [])
        if sentiment_hist:
            st.markdown("**Sentiment Over Time:**")
            sent_df = pd.DataFrame(sentiment_hist)
            sent_df["start"] = pd.to_datetime(sent_df["start"])
            fig2 = px.line(sent_df, x="start", y="avg_sentiment",
                          labels={"start": "Week", "avg_sentiment": "Sentiment"},
                          color_discrete_sequence=["#667eea"])
            fig2.add_hline(y=0, line_dash="dash", line_color="gray")
            fig2.update_layout(
                height=250,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="white"),
            )
            st.plotly_chart(fig2, use_container_width=True)

        # Communication fingerprint
        style = behav.get("communication_style", {})
        if style:
            st.markdown("**Communication Fingerprint:**")
            col1, col2, col3 = st.columns(3)
            col1.write(f"Formality: `{style.get('formality', 'N/A')}`")
            col2.write(f"Depth: `{style.get('avg_depth', 'N/A')}`")
            col3.write(f"Humor: `{style.get('humor_level', 'N/A')}`")

        # Context memory
        memory = behav.get("context_memory", [])
        if memory:
            st.markdown("**Context Memory (for conversation resurrection):**")
            for m in memory[:5]:
                st.write(f"- {m.get('fact', '')} *(from {m.get('source_date', 'unknown')})*")


# ==================== PAGE 3: ACTION QUEUE ====================
elif page == "Action Queue":
    st.markdown("## Autonomous Action Queue")
    st.markdown("The system has analyzed your relationships and generated these prioritized actions.")

    actions_df = load_actions()
    if actions_df.empty:
        st.warning("No actions yet. Run the pipeline first.")
        st.stop()

    pending = actions_df[actions_df["status"] == "pending"]
    resolved = actions_df[actions_df["status"] != "pending"]

    st.markdown(f"**{len(pending)} pending actions** | {len(resolved)} resolved")
    st.divider()

    for _, action in pending.iterrows():
        urgency_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(action["urgency"], "⚪")
        urgency_label = {"high": "URGENT", "medium": "ATTENTION", "low": "SUGGESTION"}.get(action["urgency"], "")

        with st.container():
            st.markdown(f"### {urgency_icon} {urgency_label}: {action['title']}")
            st.markdown(f"**Why:** {action['reasoning']}")

            if action.get("draft_message"):
                st.markdown("**Draft message:**")
                st.code(action["draft_message"], language=None)

            # Pipeline Trace for this action
            with st.expander("🔍 Why was this generated? (Pipeline Trace)"):
                traces = get_action_traces(action["id"])
                if traces:
                    prev_stage = ""
                    for t in traces:
                        if t["stage"] != prev_stage:
                            st.markdown(f"**{t['stage']}**")
                            prev_stage = t["stage"]
                        st.markdown(f"├── {t['icon']} {t['detail']}")
                else:
                    st.write("No trace data available.")

            col1, col2, col3 = st.columns(3)
            if col1.button("✅ Accept", key=f"accept_{action['id']}", type="primary"):
                record_feedback(action["id"], "accept")
                st.success("Accepted! Message ready to send.")
                st.rerun()
            if col2.button("❌ Dismiss", key=f"dismiss_{action['id']}"):
                record_feedback(action["id"], "dismiss")
                st.info("Dismissed. System will learn from this.")
                st.rerun()
            if col3.button("⏰ Snooze", key=f"snooze_{action['id']}"):
                record_feedback(action["id"], "snooze")
                st.info("Snoozed for later.")
                st.rerun()

            st.divider()

    if not resolved.empty:
        with st.expander(f"Resolved Actions ({len(resolved)})"):
            for _, action in resolved.iterrows():
                st.write(f"[{action['status'].upper()}] {action['title']}")


# ==================== PAGE 4: PIPELINE TRACE ====================
elif page == "Pipeline Trace":
    st.markdown("## Pipeline Trace — Full Explainability")
    st.markdown("See exactly **why** each action was generated, traced through all 7 pipeline stages.")

    if not db_exists():
        st.warning("No data yet. Run the pipeline first.")
        st.stop()

    scores_df = load_scores()
    if scores_df.empty:
        st.stop()

    selected_contact = st.selectbox(
        "Select contact to trace",
        scores_df.sort_values("health_score")["contact"].tolist(),
        format_func=lambda c: f"{c} (Health: {scores_df[scores_df['contact']==c]['health_score'].values[0]:.0f})"
    )

    if selected_contact:
        traces = get_traces(selected_contact)

        if not traces:
            st.warning("No trace data. Re-run the pipeline to generate traces.")
            st.stop()

        # Group by stage
        current_stage = ""
        stage_colors = {
            "Ingestion": "#4488ff",
            "Feature Extraction": "#44bbff",
            "Behavioral Analysis": "#aa66ff",
            "Scoring Engine": "#ffaa00",
            "Decision Engine": "#ff6644",
            "Action Execution": "#44bb44",
        }

        for i, t in enumerate(traces):
            if t["stage"] != current_stage:
                current_stage = t["stage"]
                color = stage_colors.get(current_stage, "#888888")
                st.markdown(
                    f'<div style="background:{color}22; border-left:4px solid {color}; '
                    f'padding:8px 16px; margin-top:16px; border-radius:0 8px 8px 0;">'
                    f'<strong style="color:{color};">STAGE {t["order"]}: {current_stage.upper()}</strong></div>',
                    unsafe_allow_html=True,
                )

            is_last = (i == len(traces) - 1) or (traces[i + 1]["stage"] != current_stage)
            connector = "└──" if is_last else "├──"

            st.markdown(
                f'<div style="font-family:monospace; padding:2px 0 2px 24px; color:#ddd;">'
                f'{connector} {t["icon"]} {t["detail"]}</div>',
                unsafe_allow_html=True,
            )

        st.divider()
        st.markdown("### What This Means")
        st.info(
            "Every action in the Action Queue is the result of data flowing through all 7 stages. "
            "No black boxes — you can trace exactly how raw messages became a specific recommendation."
        )


# ==================== PAGE 5: WEEKLY DIGEST ====================
elif page == "Weekly Digest":
    st.markdown("## Weekly Relationship Digest")

    if not db_exists():
        st.warning("No data yet. Run the pipeline first.")
        st.stop()

    if st.button("Generate Fresh Digest", type="primary"):
        with st.spinner("Generating digest with AI..."):
            digest = generate_weekly_digest()
        st.session_state["digest"] = digest

    if "digest" in st.session_state:
        st.markdown(st.session_state["digest"])
    else:
        st.info("Click above to generate your weekly digest.")

    st.divider()

    # Health distribution chart
    scores_df = load_scores()
    if not scores_df.empty:
        st.markdown("### Health Score Distribution")
        fig = px.histogram(scores_df, x="health_score", nbins=10,
                          color_discrete_sequence=["#667eea"],
                          labels={"health_score": "Health Score", "count": "Contacts"})
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Decay status pie
        st.markdown("### Relationship Status Breakdown")
        status_counts = scores_df["decay_status"].value_counts().reset_index()
        status_counts.columns = ["Status", "Count"]
        fig2 = px.pie(status_counts, values="Count", names="Status",
                      color="Status",
                      color_discrete_map={
                          "healthy": "#44bb44", "mild_decay": "#88bb44",
                          "warning": "#ffaa00", "critical": "#ff4444",
                      })
        fig2.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
        )
        st.plotly_chart(fig2, use_container_width=True)


# ==================== PAGE 6: INSIGHTS ====================
elif page == "Insights & Patterns":
    st.markdown("## Insights & Patterns")

    if not db_exists():
        st.warning("No data yet. Run the pipeline first.")
        st.stop()

    features = load_features()
    scores_df = load_scores()
    behavioral = load_behavioral()

    # Insight 1: Response time patterns
    st.markdown("### Your Communication Patterns")

    peak_hours = {}
    for contact, feat in features.items():
        h = feat.get("peak_active_hour", 12)
        peak_hours[contact] = h

    if peak_hours:
        hours_df = pd.DataFrame(list(peak_hours.items()), columns=["Contact", "Peak Hour"])
        overall_peak = hours_df["Peak Hour"].mode().iloc[0] if not hours_df.empty else 12
        period = "morning" if overall_peak < 12 else "afternoon" if overall_peak < 17 else "evening" if overall_peak < 21 else "night"
        st.info(f"You're most active in the **{period}** (peak hour: {overall_peak}:00). Most of your conversations happen around this time.")

    st.divider()

    # Insight 2: Reciprocity analysis
    st.markdown("### Reciprocity Map")
    recip_data = []
    for contact, feat in features.items():
        recip_data.append({
            "Contact": contact,
            "You Initiate %": round(feat.get("initiation_ratio", 0.5) * 100),
            "They Initiate %": round((1 - feat.get("initiation_ratio", 0.5)) * 100),
        })

    if recip_data:
        recip_df = pd.DataFrame(recip_data)
        fig = px.bar(recip_df, x="Contact", y=["You Initiate %", "They Initiate %"],
                    barmode="stack", color_discrete_sequence=["#667eea", "#764ba2"])
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            yaxis_title="Initiation %",
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # Insight 3: Half-life comparison
    st.markdown("### Relationship Half-Lives")
    st.markdown("*How quickly does engagement decay? Shorter half-life = needs more frequent nurturing.*")

    if not scores_df.empty:
        hl_df = scores_df[["contact", "half_life_days"]].sort_values("half_life_days")
        fig = px.bar(hl_df, x="contact", y="half_life_days",
                    color="half_life_days",
                    color_continuous_scale=["#ff4444", "#ffaa00", "#44bb44"],
                    labels={"contact": "Contact", "half_life_days": "Half-Life (days)"})
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # Insight 4: Emotional trajectories
    st.markdown("### Emotional Trajectories")
    for contact, behav_data in behavioral.items():
        traj = behav_data.get("emotional_trajectory", "unknown")
        icon = {"improving": "📈", "stable": "➡️", "declining": "📉", "volatile": "🔀"}.get(traj, "❓")
        st.write(f"{icon} **{contact}**: {traj}")

    st.divider()

    # Insight 5: Feedback learning
    st.markdown("### System Learning (Feedback Loop)")
    stats = get_feedback_stats()
    if stats["total_feedback"] > 0:
        st.metric("Total Actions Reviewed", stats["total_feedback"])
        col1, col2 = st.columns(2)
        col1.metric("Acceptance Rate", f"{stats['acceptance_rate']}%")
        col2.metric("Dismissal Rate", f"{stats['dismissal_rate']}%")

        if stats["per_action_type"]:
            st.markdown("**Acceptance by Action Type:**")
            for t in stats["per_action_type"]:
                st.write(f"- {t['type']}: {t['rate']}% accepted ({t['total']} total)")
    else:
        st.info("No feedback recorded yet. Accept or dismiss actions in the Action Queue to help the system learn!")
