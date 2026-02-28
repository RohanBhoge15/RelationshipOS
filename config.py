"""Central configuration for RelationshipOS."""
import os
from dotenv import load_dotenv

load_dotenv()

# API Keys
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Database
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "relationship_os.db")

# Scoring weights
SCORING_WEIGHTS = {
    "rhythm": 0.20,
    "reciprocity": 0.15,
    "sentiment_trend": 0.15,
    "response_velocity": 0.15,
    "depth": 0.10,
    "event_awareness": 0.10,
    "recency": 0.15,
}

# Decay thresholds
DECAY_THRESHOLDS = {
    "critical": 2.5,   # std devs above normal gap
    "warning": 1.5,
    "healthy": 1.0,
}

# Social energy default budget
DEFAULT_WEEKLY_ENERGY = 7

# LLM routing config
LLM_ROUTES = {
    "heavy_analysis": ["gemini", "openrouter", "groq"],
    "fast_classification": ["groq", "gemini", "openrouter"],
    "message_drafting": ["gemini", "openrouter", "groq"],
}
