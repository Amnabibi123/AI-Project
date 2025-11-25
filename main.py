import tkinter as tk
from textblob import TextBlob
from tkinter import messagebox, scrolledtext
from google import genai
from google.genai.errors import APIError
import os
import threading
import time
import datetime
import sqlite3
# NEW IMPORTS FOR DATA ANALYSIS
import pandas as pd
import numpy as np 
# --------------------------------

# --- 1. Global Variables & Gemini Client Setup ---
DB = "studyfocus.db"
_timer_thread = None
_timer_running = False
_start_time = None
GEMINI_MODEL = "gemini-2.5-flash"
API_AVAILABLE = False
client = None 

try:
    # Initialize client to use GEMINI_API_KEY environment variable
    client = genai.Client()
    API_AVAILABLE = True
    print("Gemini API Client initialized successfully.")
except Exception as e:
    print("Warning: Gemini API Key not found or setup failed. Using fallback text suggestions.")
    API_AVAILABLE = False

# --- Data Analysis Setup ---
DATA_FILE = "StudyFocus_Merged_Dataset_Cleaned.csv" 
study_data = None 
average_study_hours = 0
average_performance = 0
# --------------------------------

# --- 2. Database & Data Analysis Functions ---

def init_db():
    # ... (existing init_db function) ...
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS sessions
                 (id INTEGER PRIMARY KEY, start TEXT, end TEXT, duration INTEGER,
                  mood TEXT, note TEXT, suggestion TEXT)''')
    conn.commit()
    conn.close()

def save_session(start, end, duration, mood, note, suggestion):
    # ... (existing save_session function) ...
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("INSERT INTO sessions (start,end,duration,mood,note,suggestion) VALUES (?,?,?,?,?,?)",
              (start, end, duration, mood, note, suggestion))
    conn.commit()
    conn.close()

def show_history(parent):
    # ... (existing show_history function) ...
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT start, duration, mood, note FROM sessions ORDER BY id DESC LIMIT 10")
    rows = c.fetchall()
    conn.close()

    w = tk.Toplevel(parent)
    w.title("Session History (Last 10)")
    w.geometry("600x400")
    
    tk.Label(w, text="--- Recent Study Sessions ---", font=("Arial", 14, "bold")).pack(pady=10)
    
    txt = scrolledtext.ScrolledText(w, width=75, height=15, font=("Arial", 9))
    txt.pack(padx=10, pady=5)
    
    if not rows:
        txt.insert(tk.END, "No sessions recorded yet.")
    else:
        for r in rows:
            start_time_dt = datetime.datetime.fromisoformat(r[0])
            start_time_str = start_time_dt.strftime("%Y-%m-%d %H:%M")
            txt.insert(tk.END, f"Date: {start_time_str}\n")
            txt.insert(tk.END, f"Duration: {r[1]} minutes\n")
            txt.insert(tk.END, f"Mood: {r[2]} | Input: '{r[3]}'\n")
            txt.insert(tk.END, "---\n")
            
    txt.config(state=tk.DISABLED)

# --- NEW FUNCTION: Data Loading and Analysis ---
def load_and_analyze_data():
    """Loads the merged study data and calculates key statistics."""
    global study_data, average_study_hours, average_performance
    try:
        # Load the merged dataset created in the previous step
        study_data = pd.read_csv(DATA_FILE)
        
        # Calculate key metrics (handling potential NaN values)
        study_hours = study_data['Study_Hours_Total'].dropna()
        performance = study_data['Performance_General_Score'].dropna()
        
        average_study_hours = study_hours.mean()
        average_performance = performance.mean()
        
        print(f"\nDataset loaded successfully. Avg Study Hours (Sample): {average_study_hours:.2f} | Avg Performance (Sample): {average_performance:.2f}")

    except FileNotFoundError:
        print(f"\nWarning: Data file '{DATA_FILE}' not found. Data-driven suggestions disabled.")
        study_data = None
    except KeyError as e:
        print(f"\nError: Data file is missing required column: {e}. Check merge process.")
        study_data = None
# ---------------------------------------------


# --- 3. Mood Analysis & Suggestion Logic ---

def analyze_text(text):
    # ... (existing analyze_text function) ...
    """Detects mood based on sentiment polarity and keywords."""
    if not text.strip():
        return "Neutral"
    blob = TextBlob(text)
    pol = blob.sentiment.polarity
    
    if pol > 0.3:
        return "Positive"
    elif pol < -0.3:
        return "Stressed"
    else:
        low = text.lower()
        if any(w in low for w in ["tired", "sleepy", "exhausted", "burnout"]):
            return "Tired"
        elif any(w in low for w in ["bored", "distracted", "cant focus"]):
            return "Distracted"
        return "Neutral"

def get_suggestion(mood, input_text):
    """Gives a personalized suggestion. Uses Gemini or falls back to local."""
    fallback_suggestions = {
        "Positive": "Great Focus! Start a **50-min** session. Keep the energy high!",
        "Neutral": "Try a **25-min Pomodoro**. Remove all distractions and set a micro-goal.",
        "Stressed": "🚨 Take a 5-min breathing break. Hydrate and then try a shorter 15-min session.",
        "Tired": "😴 Power Nap or Stretch! Don't start deep study. Take a 10-min break first.",
        "Distracted": "Turn off ALL notifications. Use focus music. Try a **20-min focused session**."
    }

    # --- NEW DATA-DRIVEN CONTEXT INJECTION ---
    data_context = ""
    if study_data is not None:
        data_context = (
            f"Based on historical sample data, the average successful student studies for {average_study_hours:.2f} hours, "
            f"achieving an average performance score of {average_performance:.2f}. Use this to contextualize your advice."
        )
    # -------------------------------------------

    if API_AVAILABLE:
        prompt = (
            f"You are a compassionate study coach. The student's raw input is: '{input_text}'. "
            f"Their detected core mood is: {mood}. "
            f"{data_context} " # Inject the data context here
            "Give a 3-point personalized, actionable study plan or break suggestion. "
            "Keep the tone encouraging and professional. Start with a direct suggestion (e.g., 'Try a 25-minute Pomodoro...')."
        )
        try:
            response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            return response.text
        except Exception as e:
            print(f"Gemini API content generation failed: {e}. Falling back to local tips.")
            return fallback_suggestions.get(mood, fallback_suggestions["Neutral"])
    
    return fallback_suggestions.get(mood, fallback_suggestions["Neutral"])


# --- 4. Timer Functions ---
# ... (All existing timer functions remain unchanged) ...

def _save_current_session():
    """Calculates duration and saves the session data. Called when session ends or is stopped."""
    global _start_time
    
    if _start_time: 
        end = datetime.datetime.now()
        # Duration is calculated in minutes (rounding down)
        duration = int((end - _start_time).total_seconds() // 60)
        
        # Data retrieval for saving (Uses globals defined in GUI setup)
        mood_text = mood_entry.get()
        detected_mood = analyze_text(mood_text)
        current_suggestion = suggestion_box.get('1.0', tk.END).strip()
        
        save_session(_start_time.isoformat(), end.isoformat(), duration, detected_mood, mood_text, current_suggestion)
        _start_time = None # Reset start time

def timer_loop(seconds):
    """The main timer logic run in a separate thread."""
    global _timer_running, _start_time
    
    _timer_running = True
    _start_time = datetime.datetime.now()
    end_time = time.time() + seconds
    
    while _timer_running and time.time() < end_time:
        remaining = int(end_time - time.time())
        h = remaining // 3600
        m = (remaining % 3600) // 60
        s = remaining % 60
        timer_label.config(text=f"{h:02d}:{m:02d}:{s:02d}")
        time.sleep(1)
        
    if _timer_running:
        # Session finished successfully (timer hit zero)
        _timer_running = False
        timer_label.config(text="00:00:00", fg="green")
        messagebox.showinfo("Focus Session", "Session complete! Time for a well-deserved break.")
        
        _save_current_session() # Save completed session

def start_timer():
    """Starts the timer thread."""
    global _timer_thread, _timer_running
    
    if _timer_running:
        messagebox.showwarning("Timer", "Timer already running.")
        return
        
    minutes = minutes_var.get()
    if minutes < 1: # Minimum 1 minute allowed
        messagebox.showerror("Error", "Duration must be at least 1 minute.")
        return
        
    seconds = minutes * 60
    _timer_thread = threading.Thread(target=timer_loop, args=(seconds,), daemon=True) 
    _timer_thread.start()
    timer_label.config(fg="red")
    
def stop_timer():
    """Stops the timer thread and saves the partial session."""
    global _timer_running
    if _timer_running:
        _timer_running = False # Stops the loop
        timer_label.config(fg="black")
        
        _save_current_session() # Save partially completed session
        
        messagebox.showinfo("Timer Stopped", "Session prematurely ended.")
    else:
        messagebox.showinfo("Timer", "No active timer to stop.")

# --- 5. Main Controller Function ---

def analyze_and_suggest():
    # ... (existing analyze_and_suggest function) ...
    """Reads input, calls the agent logic, and updates the GUI."""
    text = mood_entry.get()
    
    if not text:
        messagebox.showwarning("Input Error", "Please tell me how you feel first!")
        return
        
    detected_mood = analyze_text(text)
    suggestion = get_suggestion(detected_mood, text) 
    
    mood_result_label.config(text=f"Detected Mood: {detected_mood}", 
                             fg="#00796B" if detected_mood in ["Positive", "Neutral"] else "#D32F2F")
    
    suggestion_box.config(state=tk.NORMAL)
    suggestion_box.delete('1.0', tk.END)
    suggestion_box.insert(tk.END, suggestion)
    suggestion_box.config(state=tk.DISABLED)
    
# --- 6. GUI Setup (Tkinter) ---
# ... (Existing GUI setup code remains here) ...

window = tk.Tk()
window.title("StudyFocus AI - Smart Mood Advisor")
window.geometry("600x650") 

# Title and Info
title = tk.Label(window, text="StudyFocus AI", font=("Arial", 22, "bold"), fg="#1E88E5")
title.pack(pady=10)
info = tk.Label(window, text="Text-Based Mood Detector & Gemini-Powered Study Advisor", font=("Arial", 10))
info.pack()

# Mood Input
mood_label = tk.Label(window, text="💬 How do you feel right now?", font=("Arial", 12))
mood_label.pack(pady=10)

mood_entry = tk.Entry(window, width=70, font=("Arial", 10))
mood_entry.pack(pady=5, padx=20)

# Analyze Button
analyze_button = tk.Button(window, text="🧠 Analyze Mood & Get AI Suggestion", command=analyze_and_suggest, 
                         bg="#4CAF50", fg="white", font=("Arial", 12, "bold"))
analyze_button.pack(pady=10)

# Results Display
mood_result_label = tk.Label(window, text="", font=("Arial", 14, "bold"))
mood_result_label.pack(pady=5)

# Suggestion Box
tk.Label(window, text="AI Personalized Plan:", font=("Arial", 10)).pack(pady=5)
suggestion_box = tk.Text(window, height=8, width=70, wrap=tk.WORD, font=("Arial", 10))
suggestion_box.pack(pady=5, padx=20)
suggestion_box.config(state=tk.DISABLED)

# --- Timer Controls ---
tk.Label(window, text="⏲️ Focus Session Length (minutes)", font=("Arial", 12)).pack(pady=10)
frame_timer = tk.Frame(window)
frame_timer.pack()

minutes_var = tk.IntVar(value=25)
# from_=1 allows minimum 1 minute
tk.Spinbox(frame_timer, from_=1, to=120, textvariable=minutes_var, width=5, font=("Arial", 12)).grid(row=0, column=0, padx=10)

timer_label = tk.Label(window, text="00:00:00", font=("Helvetica", 36, "bold"), fg="black")
timer_label.pack(pady=5)

frame_buttons = tk.Frame(window)
frame_buttons.pack(pady=5)

tk.Button(frame_buttons, text="▶️ Start Focus", command=start_timer, bg="#00C853", fg="white", font=("Arial", 10)).grid(row=0, column=0, padx=10)
tk.Button(frame_buttons, text="⏹️ Stop Focus", command=stop_timer, bg="#FF3D00", fg="white", font=("Arial", 10)).grid(row=0, column=1, padx=10)
tk.Button(frame_buttons, text="📚 View History", command=lambda: show_history(window), bg="#607D8B", fg="white", font=("Arial", 10)).grid(row=0, column=2, padx=10)


# --- 7. Run Program ---
init_db() 
# CALL THE NEW DATA LOADING FUNCTION HERE
load_and_analyze_data()
window.mainloop()