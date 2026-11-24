
import sqlite3
from pathlib import Path
from getpass import getpass
from pwdlib import PasswordHash

# Database location
BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE = BASE_DIR / "database" / "marauders_map.db"

password_hash = PasswordHash.recommended()

# Connect to database
connection = sqlite3.connect(DATABASE)
cursor = connection.cursor()

# Add password_hash column if it doesn't exist
columns = [
    row[1] for row in cursor.execute(
        "PRAGMA table_info(staff)"
    ).fetchall()
]

if "password_hash" not in columns:
    cursor.execute(
        "ALTER TABLE staff ADD COLUMN password_hash TEXT"
    )

# Get staff details
staff_id = input("Enter Staff ID: ").strip().upper()

staff = cursor.execute(
    "SELECT name FROM staff WHERE staff_id = ?",
    (staff_id,)
).fetchone()

if staff is None:
    print("Staff member not found!")
else:
    print("Setting password for:", staff[0])

    password = getpass("Enter new password: ")
    confirm_password = getpass("Confirm password: ")

    if len(password) < 8:
        print("Password must contain at least 8 characters.")

    elif password != confirm_password:
        print("Passwords do not match.")

    else:
        hashed_password = password_hash.hash(password)

        cursor.execute(
            """
            UPDATE staff
            SET password_hash = ?
            WHERE staff_id = ?
            """,
            (hashed_password, staff_id)
        )

        connection.commit()
        print("Staff password created successfully!")

connection.close()
