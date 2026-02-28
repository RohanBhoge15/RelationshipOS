"""Stage 1: Data Ingestion — Parse chat exports into structured SQLite storage."""
import re
import sqlite3
import os
from datetime import datetime
from config import DB_PATH


def init_db():
    """Create database tables."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            sender TEXT NOT NULL,
            contact TEXT NOT NULL,
            message TEXT NOT NULL,
            is_user INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS contacts (
            name TEXT PRIMARY KEY,
            total_messages INTEGER DEFAULT 0,
            first_seen TEXT,
            last_seen TEXT
        );
        CREATE TABLE IF NOT EXISTS features (
            contact TEXT PRIMARY KEY,
            data JSON
        );
        CREATE TABLE IF NOT EXISTS scores (
            contact TEXT PRIMARY KEY,
            health_score REAL,
            rhythm_score REAL,
            reciprocity_score REAL,
            sentiment_trend REAL,
            response_velocity REAL,
            depth_score REAL,
            event_awareness REAL,
            recency_score REAL,
            decay_status TEXT,
            half_life_days REAL,
            ghosting_risk REAL,
            explanation TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contact TEXT,
            action_type TEXT,
            urgency TEXT,
            title TEXT,
            description TEXT,
            draft_message TEXT,
            reasoning TEXT,
            status TEXT DEFAULT 'pending',
            created_at TEXT,
            resolved_at TEXT
        );
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_id INTEGER,
            response TEXT,
            timestamp TEXT
        );
        CREATE TABLE IF NOT EXISTS behavioral_analysis (
            contact TEXT PRIMARY KEY,
            sentiment_history JSON,
            topics JSON,
            important_events JSON,
            communication_style JSON,
            emotional_trajectory TEXT,
            context_memory JSON
        );
        CREATE TABLE IF NOT EXISTS pipeline_trace (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contact TEXT NOT NULL,
            stage TEXT NOT NULL,
            stage_order INTEGER NOT NULL,
            icon TEXT,
            detail TEXT NOT NULL,
            created_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_messages_contact ON messages(contact);
        CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp);
        CREATE INDEX IF NOT EXISTS idx_actions_status ON actions(status);
        CREATE INDEX IF NOT EXISTS idx_trace_contact ON pipeline_trace(contact);
    """)
    conn.commit()
    conn.close()


def parse_whatsapp(file_path: str) -> list[dict]:
    """Parse WhatsApp chat export format. Supports both standard and tagged formats."""
    # Tagged format: MM/DD/YY, HH:MM AM/PM - Sender [Contact]: Message
    tagged_pattern = r"(\d{1,2}/\d{1,2}/\d{2,4},\s\d{1,2}:\d{2}\s[AP]M)\s-\s(.+?)\s\[(.+?)\]:\s(.+)"
    # Standard format: MM/DD/YY, HH:MM AM/PM - Sender: Message
    standard_pattern = r"(\d{1,2}/\d{1,2}/\d{2,4},\s\d{1,2}:\d{2}\s[AP]M)\s-\s([^:]+):\s(.+)"
    messages = []

    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            # Try tagged format first (synthetic data)
            match = re.match(tagged_pattern, line)
            if match:
                timestamp_str, sender, contact_tag, message = match.groups()
                try:
                    ts = datetime.strptime(timestamp_str, "%m/%d/%y, %I:%M %p")
                except ValueError:
                    try:
                        ts = datetime.strptime(timestamp_str, "%m/%d/%Y, %I:%M %p")
                    except ValueError:
                        continue
                is_user = sender.strip().lower() == "you"
                messages.append({
                    "timestamp": ts.isoformat(),
                    "sender": sender.strip(),
                    "contact": contact_tag.strip(),
                    "message": message.strip(),
                    "is_user": is_user,
                })
                continue

            # Standard WhatsApp format
            match = re.match(standard_pattern, line)
            if match:
                timestamp_str, sender, message = match.groups()
                try:
                    ts = datetime.strptime(timestamp_str, "%m/%d/%y, %I:%M %p")
                except ValueError:
                    try:
                        ts = datetime.strptime(timestamp_str, "%m/%d/%Y, %I:%M %p")
                    except ValueError:
                        continue
                is_user = sender.strip().lower() == "you"
                messages.append({
                    "timestamp": ts.isoformat(),
                    "sender": sender.strip(),
                    "contact": None,  # Will be resolved
                    "message": message.strip(),
                    "is_user": is_user,
                })

    return messages


def _resolve_contacts(messages: list[dict]) -> list[dict]:
    """Figure out contact names from message flow."""
    # If contacts already tagged (synthetic data), just fill in "You" messages
    if messages and messages[0].get("contact"):
        return messages

    # Standard format: resolve from surrounding context
    current_contact = None
    for m in messages:
        if not m["is_user"]:
            current_contact = m["sender"]
            m["contact"] = current_contact
        else:
            m["contact"] = current_contact or "Unknown"

    return messages


def ingest(file_path: str) -> dict:
    """Main ingestion pipeline — parse file and store in SQLite."""
    init_db()

    messages = parse_whatsapp(file_path)
    if not messages:
        return {"status": "error", "message": "No messages parsed"}

    messages = _resolve_contacts(messages)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Clear old data
    c.execute("DELETE FROM messages")
    c.execute("DELETE FROM contacts")

    # Insert messages
    for m in messages:
        c.execute(
            "INSERT INTO messages (timestamp, sender, contact, message, is_user) VALUES (?, ?, ?, ?, ?)",
            (m["timestamp"], m["sender"], m["contact"], m["message"], int(m["is_user"])),
        )

    # Build contacts summary
    c.execute("""
        INSERT INTO contacts (name, total_messages, first_seen, last_seen)
        SELECT contact, COUNT(*), MIN(timestamp), MAX(timestamp)
        FROM messages WHERE contact != 'Unknown'
        GROUP BY contact
    """)

    conn.commit()

    # Get stats
    c.execute("SELECT COUNT(DISTINCT name) FROM contacts")
    n_contacts = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM messages")
    n_messages = c.fetchone()[0]

    conn.close()

    return {
        "status": "success",
        "contacts": n_contacts,
        "messages": n_messages,
    }
