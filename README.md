# RelationshipOS

### AI-Powered Relationship Intelligence Engine

> **Don't just communicate. Automate the intelligence behind your relationships.**

RelationshipOS is an autonomous 7-stage pipeline that ingests raw chat data, extracts behavioral patterns, scores every relationship, detects decay before it's too late, and generates ready-to-send actions — all without manual effort.

**Built for the AI & Automation Hackathon**

---

## System Architecture

<p align="center">
  <img src="RelationshipOS_SystemArchitecture.svg" alt="RelationshipOS System Architecture" width="100%"/>
</p>

---

## The Core Idea

Most people don't lose relationships because they stop caring — they lose them because **life gets busy and no one keeps track**.

RelationshipOS solves this with one key insight:

> **Decay is relative, not absolute.** You talk to your best friend daily but your cousin monthly. Missing 2 days with your best friend IS decay. Missing 2 weeks with your cousin is NOT.

The system learns each relationship's **natural rhythm** and detects deviation from **that** baseline — not a generic threshold.

---

## 7-Stage Autonomous Pipeline

### Stage 1: Data Ingestion
Parses WhatsApp/Telegram chat exports into structured format and stores in SQLite. Supports both standard and multi-contact exports. Normalizes timestamps, identifies senders, and resolves contact attribution.

### Stage 2: Feature Extraction (Pure Python — Zero LLM Cost)
Extracts 20+ behavioral features per contact using Pandas/NumPy:
- Message frequency & conversation session detection
- Response time averages, medians, and trends
- Initiation ratio (who starts conversations more)
- Message length & emoji density
- Conversation gap patterns & rhythm baseline
- Relationship half-life calculation

### Stage 3: Behavioral Analysis (VADER + LLM)
Combines local VADER sentiment analysis with LLM-powered deep analysis:
- Sentiment scoring in rolling weekly windows
- Topic extraction & important event detection
- Communication style profiling (formality, depth, humor, emoji usage)
- Emotional trajectory tracking (improving / stable / declining / volatile)
- Context memory extraction for conversation resurrection

### Stage 4: Relationship Scoring Engine
Computes a composite **Health Score (0-100)** from 7 weighted sub-scores:

| Sub-Score | What It Measures | Method |
|-----------|-----------------|--------|
| Rhythm Score | Does current gap match established frequency? | Statistical (z-score from rolling average) |
| Reciprocity Score | How balanced is initiation effort? | Ratio calculation |
| Sentiment Trend | Is emotional tone improving or declining? | VADER + trend analysis |
| Response Velocity | Are response times stable or worsening? | Time-series analysis |
| Depth Score | Small talk vs. meaningful conversation ratio | Message length heuristics |
| Event Awareness | Are important moments being acknowledged? | LLM event tracking |
| Recency Factor | Time-weighted freshness of interaction | Exponential decay function |

Also computes: **Decay Status** (healthy/mild/warning/critical), **Ghosting Risk %**, and **LLM-generated natural language explanation** per contact.

### Stage 5: Decision Engine
Rule-based logic combined with LLM reasoning:
- Critical decay triggers urgent reconnect actions
- Unfollowed important events get flagged
- Reciprocity imbalance generates insights
- Ghosting risk above threshold triggers alerts
- All actions ranked and capped by **Social Energy Budget**

### Stage 6: Action Execution
Generates personalized, ready-to-send messages:
- Each draft **matches the contact's communication style** (formality, emoji usage, humor level)
- References specific context for **conversation resurrection** ("Ask about her startup demo day")
- Also generates AI-powered **Weekly Relationship Digest**

### Stage 7: Feedback Loop
Every user action (Accept / Dismiss / Snooze) is recorded:
- Tracks acceptance rate per contact and per action type
- Learns which suggestions the user values
- System improves over time — the more you use it, the smarter it gets
- **100% local computation for Feedback Loop — zero API cost**

---

## Key Innovations

| Innovation | Description |
|-----------|-------------|
| **Relationship Half-Life** | Measures how quickly engagement decays per contact. A 3-day half-life means daily nurturing needed; 60-day means durable. |
| **Social Energy Budget** | User sets weekly capacity (e.g., "5 meaningful interactions"). System optimizes WHO those 5 should be via urgency + importance + decay. |
| **Conversation Resurrection** | When suggesting a check-in, pulls the exact topic to reference: "John mentioned his startup demo — ask how it went." |
| **Communication Fingerprint** | Each contact gets a unique style profile. Drafted messages match their preferred tone, depth, and emoji usage. |
| **Emotional Trajectory** | Tracks sentiment arc over weeks/months. Detects "conversations with Sarah trending negative for 3 weeks" — not just last-message snapshots. |
| **Pipeline Trace** | Full explainability — trace any action back through all 7 stages to see exactly why it was generated. No black boxes. |

---

## Smart LLM Router

Three API providers with automatic fallback:

| Task | Primary | Fallback | Why |
|------|---------|----------|-----|
| Heavy analysis (sentiment, topics, events) | Gemini 2.5 Flash | OpenRouter | Fast + generous free tier |
| Fast classification (scoring, profiling) | Groq (Llama 3.3 70B) | Gemini | Groq is extremely fast |
| Message drafting & reasoning | Gemini 2.5 Flash | OpenRouter | Needs quality output |
| Safety net for all | OpenRouter | — | Universal fallback |

**Philosophy:** Use LLMs only where reasoning is needed. Use algorithmic methods (VADER, Pandas, NumPy) for everything else. This shows understanding of when AI adds value vs. when it's wasteful.

---

## Visualizations

1. **Interactive Network Graph** (Pyvis) — Node size = closeness, edge thickness = frequency, color = health
2. **Radar Chart** (Plotly) — 7 sub-scores per contact at a glance
3. **Sentiment Timeline** (Plotly) — Emotional trend over weekly windows
4. **Reciprocity Stacked Bar** — Who initiates more per contact
5. **Half-Life Bar Chart** — Which relationships decay fastest
6. **Health Score Histogram** — Distribution across all contacts
7. **Decay Status Pie Chart** — Healthy vs. warning vs. critical breakdown

---

## Dashboard Screens

### Upload & Pipeline Execution
Upload chat exports or generate demo data. Watch the pipeline run autonomously through all 7 stages with live progress tracking.

<p align="center">
  <img src="assets/upload_pipeline.png" alt="Upload & Pipeline" width="90%"/>
</p>

### Relationship Network Graph
Interactive network visualization — node size = closeness, edge thickness = interaction frequency. Hover for details.

**Node Colors:** 🟢 Green = Healthy (70+) | 🟡 Yellow = At Risk (40-70) | 🔴 Red = Critical (below 40)

<p align="center">
  <img src="assets/network_graph.png" alt="Network Graph" width="90%"/>
</p>

### Health Score Table
Sortable table with health scores, decay status, half-life, and ghosting risk for every contact at a glance.

<p align="center">
  <img src="assets/health_table.png" alt="Health Table" width="90%"/>
</p>

### Contact Deep Dive
Select any contact from the dropdown to see their full profile — radar chart of all 7 sub-scores, AI-generated explanation, sentiment timeline, communication fingerprint, and context memory for conversation resurrection.

<p align="center">
  <img src="assets/radar_chart.png" alt="Contact Deep Dive & Radar Chart" width="90%"/>
</p>

### Autonomous Action Queue
Prioritized actions with draft messages matching each contact's communication style. Accept/Dismiss/Snooze buttons feed the feedback loop. Each action has a "Why was this generated?" Pipeline Trace expander.

<p align="center">
  <img src="assets/action_queue.png" alt="Action Queue" width="90%"/>
</p>

### Pipeline Trace — Full Explainability
Select any contact and trace exactly how raw messages became a specific recommendation — through all 7 pipeline stages. No black boxes.

<p align="center">
  <img src="assets/pipeline_trace.png" alt="Pipeline Trace" width="90%"/>
</p>

### Weekly Digest
AI-generated weekly summary — relationships at risk, healthy ones, action plan, and key insights.

<p align="center">
  <img src="assets/weekly_digest.png" alt="Weekly Digest" width="90%"/>
</p>

### Insights & Patterns
Communication time patterns, reciprocity map, half-life comparison, emotional trajectories, and feedback learning stats.

<p align="center">
  <img src="assets/insights.png" alt="Insights & Patterns" width="90%"/>
</p>

---

## Tech Stack (100% Free)

| Component | Tool | Purpose |
|-----------|------|---------|
| Language | Python 3.11+ | Core runtime |
| Dashboard | Streamlit | Interactive UI |
| Database | SQLite | Zero-setup structured storage |
| Data Processing | Pandas / NumPy | Feature extraction & analysis |
| Sentiment | VADER (vaderSentiment) | Local sentiment — no API needed |
| Graph Modeling | NetworkX | Relationship graph structure |
| Visualization | Plotly + Pyvis | Interactive charts & network graph |
| LLM (Primary) | Gemini 2.5 Flash | Behavioral analysis & drafting |
| LLM (Fast) | Groq (Llama 3.3) | Quick classifications |
| LLM (Fallback) | OpenRouter | Universal safety net |

---

## Setup & Run

```bash
# 1. Clone the repository
cd relationship_os

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure API keys
cp .env.example .env
# Edit .env with your Gemini, Groq, and OpenRouter API keys

# 4. Launch
streamlit run app.py
```

Open **http://localhost:8501** → Click **"Generate Synthetic Demo Data"** → Explore.

---

## Project Structure

```
relationship_os/
├── app.py                          # Streamlit dashboard (6 screens)
├── config.py                       # Central config + scoring weights
├── requirements.txt                # Dependencies
├── .env                            # API keys (not committed)
├── RelationshipOS_SystemArchitecture.svg
├── data/
│   ├── generate_synthetic.py       # Realistic 10-contact, 90-day demo data
│   └── relationship_os.db          # Auto-created SQLite database
├── pipeline/
│   ├── orchestrator.py             # Custom pipeline orchestrator
│   ├── stage1_ingest.py            # Chat parser → SQLite
│   ├── stage2_features.py          # Pure pandas feature extraction
│   ├── stage3_behavioral.py        # VADER + LLM behavioral analysis
│   ├── stage4_scoring.py           # Composite scoring engine
│   ├── stage5_decisions.py         # Rule-based + LLM decisions
│   ├── stage6_actions.py           # Message drafting + digest
│   └── stage7_feedback.py          # Feedback loop + learning
└── utils/
    ├── llm_router.py               # Smart 3-provider LLM router
    └── trace.py                    # Pipeline trace builder
```

---

## Judging Criteria Mapping

| Criteria | How RelationshipOS Delivers |
|----------|---------------------------|
| **Automation Depth** | 7-stage pipeline runs end-to-end autonomously. Makes decisions AND executes actions. Self-improving feedback loop. |
| **System Design** | Modular pipeline with custom orchestrator, smart API routing, algorithmic + LLM hybrid, state management, clear separation of concerns. |
| **Intelligence & Reasoning** | Relative decay detection, behavioral fingerprinting, emotional trajectory tracking, multi-factor weighted scoring, event memory. |
| **Innovation** | Relationship half-life, social energy budget, conversation resurrection, communication fingerprint, pipeline trace explainability. |
| **User Impact** | Draft messages ready to send. Weekly digest keeps you aware. Action queue reduces cognitive load to Accept/Dismiss. Genuinely usable. |
