from fastapi import FastAPI
from pydantic import BaseModel
import pickle
import sqlite3
from datetime import datetime

print("Booting up the AI Engine and Database...")

# 1. Load the AI Model
with open("ai_brain.pkl", "rb") as f:
    model = pickle.load(f)

# 2. Initialize the SQLite Database
def setup_database():
    # This creates a file called 'user_data.db' in your folder
    conn = sqlite3.connect("user_data.db")
    cursor = conn.cursor()
    # Create a table to store expenses if it doesn't exist yet
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            raw_text TEXT,
            category TEXT,
            amount REAL,
            date TEXT
        )
    ''')
    conn.commit()
    conn.close()

setup_database()
app = FastAPI(title="AI Expense Tracker (Stateful MVP)")

# 3. Define the incoming data structure (Now we need User ID and Amount)
class TransactionRequest(BaseModel):
    user_id: str
    raw_text: str
    amount: float

# --- ENDPOINT 1: Categorize and Save ---
@app.post("/track_expense")
def track_expense(request: TransactionRequest):
    # Predict category
    predicted_category = model.predict([request.raw_text])[0]
    
    # Save to Database
    conn = sqlite3.connect("user_data.db")
    cursor = conn.cursor()
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    cursor.execute('''
        INSERT INTO expenses (user_id, raw_text, category, amount, date)
        VALUES (?, ?, ?, ?, ?)
    ''', (request.user_id, request.raw_text, predicted_category, request.amount, current_time))
    
    conn.commit()
    conn.close()
    
    return {"status": "Saved to database!", "category": predicted_category}

# --- ENDPOINT 2: The "Savings Tip" Generator ---
@app.get("/get_insights/{user_id}")
def get_insights(user_id: str):
    conn = sqlite3.connect("user_data.db")
    cursor = conn.cursor()
    
    # Add up all the money this specific user has spent, grouped by category
    cursor.execute('''
        SELECT category, SUM(amount) FROM expenses 
        WHERE user_id = ? 
        GROUP BY category
    ''', (user_id,))
    
    history = cursor.fetchall()
    conn.close()
    
    if not history:
        return {"message": "No data for this user yet."}
    
    # Format the data into a readable dictionary
    spending_summary = {row[0]: row[1] for row in history}
    
    # Very basic AI logic for a Savings Tip based on their highest category
    highest_category = max(spending_summary, key=spending_summary.get)
    highest_amount = spending_summary[highest_category]
    
    tip = f"You have spent ₹{highest_amount} on {highest_category} recently. "
    if highest_category == "Food & Dining":
        tip += "Try cooking at home two nights this week to save an estimated ₹1,000!"
    elif highest_category == "Transport":
        tip += "Consider a monthly transit pass to cut down on daily cab fares."
    else:
        tip += "Keep an eye on this category to ensure you stay within budget."

    return {
        "user": user_id,
        "spending_summary": spending_summary,
        "smart_tip": tip
    }
