import sqlite3
import os

db_path = "c:/Users/Lenovo/OneDrive/Desktop/Ai virtual assistant/ai_interview.db"

if not os.path.exists(db_path):
    print(f"Database not found at {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

def add_column(table, column, col_type):
    try:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
        print(f"Added column {column} to {table}")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print(f"Column {column} already exists in {table}")
        else:
            print(f"Error adding column {column} to {table}: {e}")

# Adding missing columns for my new features
add_column("interviews", "total_score", "FLOAT")
add_column("feedback", "overall_report", "TEXT")

conn.commit()
conn.close()
print("Migration completed.")
