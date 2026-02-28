"""Generate realistic synthetic WhatsApp chat data for demo."""
import random
import datetime
import os

CONTACTS = {
    "Priya Sharma": {"rhythm_days": 1.5, "style": "close_friend", "topics": ["startup", "gym", "movies", "weekend plans", "family"]},
    "Arjun Mehta": {"rhythm_days": 3, "style": "good_friend", "topics": ["gaming", "college", "exams", "internship", "memes"]},
    "Kavya Nair": {"rhythm_days": 7, "style": "friend", "topics": ["books", "music", "career advice", "travel plans"]},
    "Rohan Gupta": {"rhythm_days": 2, "style": "close_friend", "topics": ["coding", "hackathon", "food", "cricket", "startup ideas"]},
    "Sneha Patel": {"rhythm_days": 14, "style": "acquaintance", "topics": ["college reunion", "job switch", "wedding"]},
    "Vikram Singh": {"rhythm_days": 5, "style": "good_friend", "topics": ["fitness", "stocks", "tech news", "side project"]},
    "Ananya Reddy": {"rhythm_days": 10, "style": "friend", "topics": ["photography", "travel", "art", "food"]},
    "Mom": {"rhythm_days": 2, "style": "family", "topics": ["health", "food", "studies", "coming home", "festivals"]},
    "Rahul (Cousin)": {"rhythm_days": 21, "style": "family", "topics": ["family event", "gaming", "vacation plan"]},
    "Deepak (Work)": {"rhythm_days": 4, "style": "colleague", "topics": ["project deadline", "meeting", "code review", "team lunch"]},
}

TEMPLATES = {
    "close_friend": {
        "greetings": ["yooo", "bro", "dude guess what", "aye", "lol check this"],
        "messages": [
            "wanna grab food today?", "that movie was insane 🔥", "you free this weekend?",
            "bro I'm so done with this assignment 😭", "check this meme lmaooo",
            "let's plan something fun", "I just had the best idea for our project",
            "you won't believe what happened today", "miss hanging out man",
            "we should hit the gym tomorrow", "sending you this reel its so funny",
            "dude I got the internship!!! 🎉", "can you help me with something real quick",
            "I'm stressed about the presentation tomorrow", "thanks for being there yesterday ❤️",
        ],
        "responses": [
            "yesss let's go!", "hahaha no way 😂", "I'm down", "same bro same",
            "let's do it!", "omg congrats!!", "sure thing", "that's amazing",
            "I feel you", "we got this 💪", "lol classic", "ofc bro anytime",
        ],
    },
    "good_friend": {
        "greetings": ["hey!", "hi there", "what's up", "yo"],
        "messages": [
            "how's the internship going?", "did you see the match yesterday?",
            "we should catch up soon", "any plans for the long weekend?",
            "I started learning something new", "how are the exams prep going?",
            "found this amazing restaurant", "you should check out this show",
            "need your advice on something", "how's everything going?",
            "heard you got a new job, congrats!", "remember that place we went to?",
        ],
        "responses": [
            "yeah it's going great!", "let's plan something", "sounds good!",
            "thanks! yeah things are good", "oh nice, tell me more",
            "haha yeah that was fun", "sure, what's up?", "doing well, you?",
        ],
    },
    "friend": {
        "greetings": ["hey", "hi!", "hello"],
        "messages": [
            "how have you been?", "long time no talk!", "saw your story, looks amazing",
            "are you coming to the event?", "happy birthday! 🎂",
            "just thought of you, hope you're doing well", "we need to catch up",
            "any recommendations for books?", "how's life treating you?",
        ],
        "responses": [
            "hey! I'm good, thanks", "yeah it's been a while!", "doing well!",
            "thanks! let's catch up soon", "aww that's sweet, I'm good!",
        ],
    },
    "family": {
        "greetings": ["hi", "hello beta", "hey"],
        "messages": [
            "did you eat?", "when are you coming home?", "take care of your health",
            "call me when you're free", "papa wants to talk to you",
            "sent you the photos from last weekend", "don't forget the festival next week",
            "how are your studies going?", "I made your favorite dish today",
            "everyone misses you at home", "uncle was asking about you",
        ],
        "responses": [
            "yes I ate!", "I'll come next weekend", "I will!", "okay calling soon",
            "thanks! looks great", "I miss everyone too ❤️", "studies are going well",
        ],
    },
    "acquaintance": {
        "greetings": ["hi", "hey"],
        "messages": [
            "are you coming to the reunion?", "congratulations on the new role!",
            "saw your post, that's awesome", "let me know if you're in town",
            "hope you're doing well!", "it was nice catching up last time",
        ],
        "responses": [
            "thanks!", "yeah hope to make it", "you too!", "sure, will do!",
        ],
    },
    "colleague": {
        "greetings": ["hi", "hey", "quick question"],
        "messages": [
            "can you review my PR?", "meeting shifted to 3pm",
            "the client loved the demo!", "are we still on for team lunch?",
            "I pushed the fix, can you check?", "great work on the presentation",
            "deadline extended to Friday", "can we sync on the project?",
            "I'll handle the backend, you take frontend?",
        ],
        "responses": [
            "sure, looking at it now", "thanks for the heads up", "awesome!",
            "yes, see you there", "sounds good", "thanks! team effort",
        ],
    },
}

# Important events to embed in conversations
IMPORTANT_EVENTS = [
    ("{name} mentioned: 'My mom's surgery is next week, really worried'", "Priya Sharma", -15),
    ("{name} said: 'I have my startup demo day on the 20th, super nervous'", "Rohan Gupta", -18),
    ("{name} mentioned: 'Just got promoted! 🎉'", "Deepak (Work)", -10),
    ("{name} said: 'Going through a rough patch with my roommate'", "Arjun Mehta", -8),
    ("{name} mentioned: 'My photography exhibition is next month'", "Ananya Reddy", -25),
    ("{name} said: 'Thinking of switching careers, need advice'", "Kavya Nair", -12),
    ("{name} mentioned: 'Grandma isn't feeling well'", "Mom", -5),
    ("{name} said: 'Planning a surprise party for dad'", "Rahul (Cousin)", -20),
]


def generate_chat_log(days_back=90, output_path=None):
    """Generate a realistic WhatsApp-style chat export."""
    if output_path is None:
        output_path = os.path.join(os.path.dirname(__file__), "sample_chat.txt")

    lines = []
    now = datetime.datetime.now()
    start = now - datetime.timedelta(days=days_back)

    all_messages = []

    for contact, meta in CONTACTS.items():
        style = meta["style"]
        templates = TEMPLATES[style]
        rhythm = meta["rhythm_days"]

        current = start + datetime.timedelta(hours=random.randint(0, 48))
        is_user = contact != "Mom"  # Mom usually initiates

        while current < now:
            # Generate a conversation burst (2-8 messages)
            burst_len = random.randint(2, 8)
            msg_time = current

            for i in range(burst_len):
                if msg_time >= now:
                    break

                if i == 0:
                    sender = contact if random.random() < 0.45 else "You"
                    text = random.choice(templates["greetings"])
                else:
                    # Alternate with some randomness
                    if i % 2 == 1:
                        sender = "You" if all_messages and all_messages[-1:] and random.random() < 0.5 else contact
                    else:
                        sender = contact if sender == "You" else "You"

                    if sender == "You":
                        text = random.choice(templates["responses"])
                    else:
                        text = random.choice(templates["messages"])

                all_messages.append((msg_time, contact, sender, text))
                msg_time += datetime.timedelta(minutes=random.randint(1, 45))

            # Next conversation gap based on rhythm with variance
            gap = max(0.5, random.gauss(rhythm, rhythm * 0.4))
            current = msg_time + datetime.timedelta(days=gap)

        # Simulate decay for some contacts (make recent gaps longer)
        # Priya: sudden silence last 6 days (she mentioned mom's surgery)
        if contact == "Priya Sharma":
            all_messages = [m for m in all_messages if not (m[1] == contact and m[0] > now - datetime.timedelta(days=6))]
        # Arjun: gradual decay — gaps increasing over last 3 weeks
        if contact == "Arjun Mehta":
            recent = [m for m in all_messages if m[1] == contact and m[0] > now - datetime.timedelta(days=21)]
            to_remove = random.sample(recent, min(len(recent) // 2, len(recent)))
            all_messages = [m for m in all_messages if m not in to_remove]

    # Inject important events
    for event_template, contact, days_ago in IMPORTANT_EVENTS:
        event_time = now + datetime.timedelta(days=days_ago)
        event_text = event_template.format(name=contact)
        # Add as a message from that contact
        clean_text = event_text.split(": '")[1].rstrip("'") if ": '" in event_text else event_text
        all_messages.append((event_time, contact, contact, clean_text))

    # Sort by time
    all_messages.sort(key=lambda x: x[0])

    # Format as WhatsApp export with contact tag for multi-contact files
    for msg_time, contact, sender, text in all_messages:
        date_str = msg_time.strftime("%m/%d/%y, %I:%M %p")
        display_sender = sender if sender != "You" else "You"
        # Embed contact in a tag so parser can resolve "You" messages correctly
        lines.append(f"{date_str} - {display_sender} [{contact}]: {text}")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Generated {len(lines)} messages across {len(CONTACTS)} contacts")
    print(f"Saved to: {output_path}")
    return output_path


if __name__ == "__main__":
    generate_chat_log()
