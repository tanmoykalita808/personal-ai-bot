import os
import sqlite3

from dotenv import load_dotenv
from groq import Groq

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    CommandHandler,
    ContextTypes,
    filters,
)

# =========================
# LOAD ENV VARIABLES
# =========================

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# =========================
# GROQ CLIENT
# =========================

client = Groq(api_key=GROQ_API_KEY)

# =========================
# DATABASE SETUP
# =========================

conn = sqlite3.connect("memory.db", check_same_thread=False)
cursor = conn.cursor()

# Messages table
cursor.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT,
    content TEXT
)
""")

# Goals table
cursor.execute("""
CREATE TABLE IF NOT EXISTS goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    goal TEXT
)
""")

# Journal table
cursor.execute("""
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry TEXT
)
""")

conn.commit()

# =========================
# MEMORY FUNCTIONS
# =========================

def save_message(role, content):

    cursor.execute(
        "INSERT INTO messages (role, content) VALUES (?, ?)",
        (role, content),
    )

    conn.commit()


def get_recent_messages(limit=10):

    cursor.execute(
        "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?",
        (limit,),
    )

    rows = cursor.fetchall()

    rows.reverse()

    messages = []

    for role, content in rows:

        messages.append({
            "role": role,
            "content": content
        })

    return messages


# =========================
# GOAL COMMAND
# =========================

async def set_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):

    goal_text = " ".join(context.args)

    if not goal_text:

        await update.message.reply_text(
            "Please write a goal after /goal"
        )

        return

    cursor.execute(
        "INSERT INTO goals (goal) VALUES (?)",
        (goal_text,),
    )

    conn.commit()

    await update.message.reply_text(
        f"Goal saved: {goal_text}"
    )


# =========================
# JOURNAL COMMAND
# =========================

async def add_journal(update: Update, context: ContextTypes.DEFAULT_TYPE):

    journal_text = " ".join(context.args)

    if not journal_text:

        await update.message.reply_text(
            "Please write something after /journal"
        )

        return

    # Save journal
    cursor.execute(
        "INSERT INTO journal (entry) VALUES (?)",
        (journal_text,),
    )

    conn.commit()

    analysis_prompt = f"""
The user wrote this journal entry:

{journal_text}

Give:
- practical reflection
- pattern detection
- concise improvement advice
- realistic actionable suggestions
"""

    try:

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": "You are a practical self-improvement AI assistant."
                },
                {
                    "role": "user",
                    "content": analysis_prompt
                }
            ],
            model="llama-3.1-8b-instant",
        )

        reply = chat_completion.choices[0].message.content

        await update.message.reply_text(reply[:4000])

    except Exception as e:

        print(e)

        await update.message.reply_text(
            "Journal saved successfully."
        )


# =========================
# DECISION COMMAND
# =========================

async def make_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):

    decision_text = " ".join(context.args)

    if not decision_text:

        await update.message.reply_text(
            "Please write a decision question after /decision"
        )

        return

    # Load profile
    with open("profile.txt", "r", encoding="utf-8") as file:
        profile_data = file.read()

    decision_prompt = f"""
User Profile:
{profile_data}

The user is asking for decision guidance:

{decision_text}

Analyze:
- alignment with long-term goals
- risks
- opportunity cost
- practical considerations
- likely best choice

Be realistic and direct.

Avoid generic motivational advice.

Give:
1. Analysis
2. Best recommendation
3. Potential risks
4. Concrete next step
"""

    try:

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": "You are a strategic AI advisor."
                },
                {
                    "role": "user",
                    "content": decision_prompt
                }
            ],
            model="llama-3.1-8b-instant",
        )

        reply = chat_completion.choices[0].message.content

        await update.message.reply_text(reply[:4000])

    except Exception as e:

        print(e)

        await update.message.reply_text(
            "Decision analysis failed."
        )

# =========================
# SUMMARY COMMAND
# =========================

async def generate_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):

    # Get recent journal entries
    cursor.execute(
        "SELECT entry FROM journal ORDER BY id DESC LIMIT 10"
    )

    journal_rows = cursor.fetchall()

    journals = "\n".join([row[0] for row in journal_rows])

    # Get recent conversations
    cursor.execute(
        "SELECT content FROM messages ORDER BY id DESC LIMIT 20"
    )

    message_rows = cursor.fetchall()

    conversations = "\n".join([row[0] for row in message_rows])

    # Load profile
    with open("profile.txt", "r", encoding="utf-8") as file:
        profile_data = file.read()

    summary_prompt = f"""
User Profile:
{profile_data}

Recent Journals:
{journals}

Recent Conversations:
{conversations}

Analyze:
- recurring patterns
- productivity trends
- emotional/behavioral patterns
- strengths shown recently
- possible risks/problems
- best focus areas now

Give:
1. Overall assessment
2. Positive trends
3. Problems detected
4. Best next actions
5. Important warning if needed

Be practical and direct.
"""

    try:

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": "You are an AI self-analysis and productivity coach."
                },
                {
                    "role": "user",
                    "content": summary_prompt
                }
            ],
            model="llama-3.1-8b-instant",
        )

        reply = chat_completion.choices[0].message.content

        await update.message.reply_text(reply[:4000])

    except Exception as e:

        print(e)

        await update.message.reply_text(
            "Summary generation failed."
        )
        
# =========================
# MAIN CHAT FUNCTION
# =========================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_message = update.message.text

    # Save user message
    save_message("user", user_message)

    # Load recent memory
    previous_messages = get_recent_messages()

    # Load profile
    with open("profile.txt", "r", encoding="utf-8") as file:
        profile_data = file.read()

    # System prompt
    system_message = {
        "role": "system",
        "content": f"""
You are a deeply personalized AI assistant.

Here is the user's profile and long-term memory:

{profile_data}

Your responsibilities:
- help with decisions
- improve productivity
- support goals
- detect bad patterns
- encourage execution
- provide practical advice
- avoid generic motivation
- balance ambition with realism
"""
    }

    # Combine memory
    messages = [system_message] + previous_messages

    try:

        # AI response
        chat_completion = client.chat.completions.create(
            messages=messages,
            model="llama-3.1-8b-instant",
        )

        reply = chat_completion.choices[0].message.content

        # Save assistant reply
        save_message("assistant", reply)

        # Send reply
        await update.message.reply_text(reply[:4000])

    except Exception as e:

        print(e)

        await update.message.reply_text(
            "Something went wrong."
        )


# =========================
# MAIN FUNCTION
# =========================

def main():

    print("Personal AI Bot is running...")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # Goal command
    app.add_handler(
        CommandHandler("goal", set_goal)
    )

    # Journal command
    app.add_handler(
        CommandHandler("journal", add_journal)
    )
     
    # Decision command
    app.add_handler(
    CommandHandler("decision", make_decision)
   )

    # Summary command
    app.add_handler(
        CommandHandler("summary", generate_summary)
    )

    # Normal chat
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    # Run bot
    app.run_polling()


# =========================
# START BOT
# =========================

if __name__ == "__main__":
    main()