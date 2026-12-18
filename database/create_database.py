
import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "marauders_map.db"
connection = sqlite3.connect(DATABASE)

try:
    cursor = connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS staff (
            staff_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            designation TEXT NOT NULL,
            office_location TEXT,
            password_hash TEXT
        )
    """)

    staff_members = [
        ("STAFF001", "Arun Kumar", "Computer Science", "Professor", "Block A"),
        ("STAFF002", "Priya Devi", "Information Technology", "Assistant Professor", "Block B"),
        ("STAFF003", "Ravi Shankar", "Mathematics", "HOD", "Block C"),
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO staff
        (staff_id, name, department, designation, office_location)
        VALUES (?, ?, ?, ?, ?)
    """, staff_members)
    connection.commit()
finally:
    connection.close()

print("Staff database created successfully!")
