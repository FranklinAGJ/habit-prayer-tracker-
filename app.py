"""
Digital Habit and Prayer Tracker - Web Version
Flask web application for Render deployment
"""

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3
import datetime
import os

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-in-production'

# Configuration
DB_FILE = "database.db"
BACKUP_FILE = "backup.txt"

# ==================== DATABASE FUNCTIONS ====================

def initialize_database():
    """Initialize SQLite database with habits table"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS habits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_name TEXT NOT NULL,
                date TEXT NOT NULL,
                status TEXT NOT NULL,
                streak INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Database error: {e}")

def get_connection():
    """Get database connection"""
    return sqlite3.connect(DB_FILE)

def calculate_streak(habit_name, cursor):
    """Calculate current streak for a habit"""
    try:
        cursor.execute("""
            SELECT date FROM habits 
            WHERE habit_name = ? AND status = 'Completed'
            ORDER BY date DESC
        """, (habit_name,))
        
        dates = cursor.fetchall()
        
        if not dates:
            return 1
        
        streak = 1
        yesterday = datetime.date.today() - datetime.timedelta(days=1)
        
        for row in dates:
            date_obj = datetime.datetime.strptime(row[0], "%Y-%m-%d").date()
            
            if date_obj == yesterday:
                streak += 1
                yesterday -= datetime.timedelta(days=1)
            elif date_obj < yesterday:
                break
        
        return streak
        
    except Exception as e:
        print(f"Error calculating streak: {e}")
        return 1

def backup_to_file():
    """Backup all database records to backup.txt"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM habits ORDER BY date DESC")
        records = cursor.fetchall()
        conn.close()
        
        with open(BACKUP_FILE, 'w') as f:
            f.write("="*70 + "\n")
            f.write("HABIT TRACKER BACKUP FILE\n")
            f.write(f"Backup Date: {datetime.datetime.now()}\n")
            f.write("="*70 + "\n\n")
            f.write(f"{'ID':<5} | {'Habit Name':<25} | {'Date':<12} | {'Status':<12} | {'Streak':<6}\n")
            f.write("-"*70 + "\n")
            
            for record in records:
                id_val, habit, date, status, streak = record
                f.write(f"{id_val:<5} | {habit:<25} | {date:<12} | {status:<12} | {streak:<6}\n")
        
    except Exception as e:
        print(f"Backup error: {e}")

# ==================== ROUTES ====================

@app.route('/')
def index():
    """Home page - display all habits"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Get unique habits with their latest streak
        cursor.execute("""
            SELECT habit_name, MAX(date) as last_date, MAX(streak) as current_streak
            FROM habits
            WHERE status = 'Completed'
            GROUP BY habit_name
            ORDER BY habit_name
        """)
        
        habits = cursor.fetchall()
        conn.close()
        
        return render_template('index.html', habits=habits, today=str(datetime.date.today()))
        
    except Exception as e:
        flash(f'Error loading habits: {e}', 'error')
        return render_template('index.html', habits=[], today=str(datetime.date.today()))

@app.route('/add_habit', methods=['POST'])
def add_habit():
    """Add a new habit"""
    try:
        habit_name = request.form.get('habit_name', '').strip()
        
        if not habit_name:
            flash('Habit name cannot be empty!', 'error')
            return redirect(url_for('index'))
        
        today = str(datetime.date.today())
        conn = get_connection()
        cursor = conn.cursor()
        
        # Check if habit already exists today
        cursor.execute("SELECT habit_name FROM habits WHERE habit_name = ? AND date = ?", 
                      (habit_name, today))
        
        if cursor.fetchone():
            flash(f'Habit "{habit_name}" already added for today!', 'warning')
            conn.close()
            return redirect(url_for('index'))
        
        # Insert new habit
        cursor.execute("""
            INSERT INTO habits (habit_name, date, status, streak) 
            VALUES (?, ?, ?, ?)
        """, (habit_name, today, "Completed", 1))
        
        conn.commit()
        conn.close()
        
        backup_to_file()
        flash(f'Habit "{habit_name}" added successfully! 🎉', 'success')
        
    except Exception as e:
        flash(f'Error adding habit: {e}', 'error')
    
    return redirect(url_for('index'))

@app.route('/mark_complete', methods=['POST'])
def mark_complete():
    """Mark a habit as completed for today"""
    try:
        habit_name = request.form.get('habit_name', '').strip()
        
        if not habit_name:
            flash('Habit name cannot be empty!', 'error')
            return redirect(url_for('index'))
        
        today = str(datetime.date.today())
        conn = get_connection()
        cursor = conn.cursor()
        
        # Check if already marked today
        cursor.execute("""
            SELECT id FROM habits 
            WHERE habit_name = ? AND date = ?
        """, (habit_name, today))
        
        if cursor.fetchone():
            flash(f'Habit "{habit_name}" already marked complete for today!', 'warning')
            conn.close()
            return redirect(url_for('index'))
        
        # Calculate streak
        streak = calculate_streak(habit_name, cursor)
        
        # Insert today's completion
        cursor.execute("""
            INSERT INTO habits (habit_name, date, status, streak) 
            VALUES (?, ?, ?, ?)
        """, (habit_name, today, "Completed", streak))
        
        conn.commit()
        conn.close()
        
        backup_to_file()
        flash(f'Habit "{habit_name}" marked complete! Streak: {streak} days 🔥', 'success')
        
    except Exception as e:
        flash(f'Error marking habit: {e}', 'error')
    
    return redirect(url_for('index'))

@app.route('/history')
def history():
    """View completion history"""
    try:
        habit_filter = request.args.get('habit', '')
        
        conn = get_connection()
        cursor = conn.cursor()
        
        if habit_filter:
            cursor.execute("""
                SELECT habit_name, date, status, streak
                FROM habits
                WHERE habit_name = ?
                ORDER BY date DESC
                LIMIT 50
            """, (habit_filter,))
        else:
            cursor.execute("""
                SELECT habit_name, date, status, streak
                FROM habits
                ORDER BY date DESC
                LIMIT 100
            """)
        
        records = cursor.fetchall()
        
        # Get unique habit names for filter
        cursor.execute("SELECT DISTINCT habit_name FROM habits ORDER BY habit_name")
        habit_names = [row[0] for row in cursor.fetchall()]
        
        conn.close()
        
        return render_template('history.html', records=records, habit_names=habit_names, current_filter=habit_filter)
        
    except Exception as e:
        flash(f'Error loading history: {e}', 'error')
        return render_template('history.html', records=[], habit_names=[], current_filter='')

@app.route('/backup')
def backup():
    """Create backup"""
    try:
        backup_to_file()
        flash('Backup created successfully! ✓', 'success')
    except Exception as e:
        flash(f'Backup error: {e}', 'error')
    
    return redirect(url_for('index'))

# Initialize database on startup
initialize_database()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
