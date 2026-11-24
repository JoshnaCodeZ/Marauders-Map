
import sqlite3

# Connect to the database
connection = sqlite3.connect("database/marauders_map.db")

cursor = connection.cursor()

# Create staff table
cursor.execute("""
CREATE TABLE IF NOT EXISTS staff (
    staff_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    department TEXT NOT NULL,
    designation TEXT NOT NULL,
    office_location TEXT
)
""")

# Add dummy staff records
staff_members = [
    ("STAFF001", "Arun Kumar", "Computer Science", "Professor", "Block A"),
    ("STAFF002", "Priya Devi", "Information Technology", "Assistant Professor", "Block B"),
    ("STAFF003", "Ravi Shankar", "Mathematics", "HOD", "Block C")
]

cursor.executemany("""
INSERT OR IGNORE INTO staff
(staff_id, name, department, designation, office_location)
VALUES (?, ?, ?, ?, ?)
""", staff_members)

connection.commit()
connection.close()

print("Staff database created successfully!")
