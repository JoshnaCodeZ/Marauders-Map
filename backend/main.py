
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from pwdlib import PasswordHash
from pathlib import Path
from datetime import datetime, timedelta, timezone, date, time
from typing import Literal
import sqlite3
import jwt

app = FastAPI(title="Marauders Map API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE = BASE_DIR / "database" / "marauders_map.db"

# Development secret: replace before deployment
SECRET_KEY = "development-secret-change-before-deployment"
ALGORITHM = "HS256"
TOKEN_EXPIRY_MINUTES = 60

password_hash = PasswordHash.recommended()
security = HTTPBearer()


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# Create database tables
@app.on_event("startup")
def create_database_tables():
    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS staff_availability (
            staff_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (staff_id) REFERENCES staff(staff_id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            student_email TEXT NOT NULL,
            staff_id TEXT NOT NULL,
            purpose TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TEXT NOT NULL,
            FOREIGN KEY (staff_id) REFERENCES staff(staff_id)
        )
    """)

    connection.commit()
    connection.close()


# Request models
class LoginRequest(BaseModel):
    staff_id: str
    password: str


class AvailabilityUpdate(BaseModel):
    status: Literal["Available", "Busy", "Unavailable"]
    expires_in_minutes: int = Field(default=60, ge=1, le=480)


class AppointmentRequest(BaseModel):
    student_name: str = Field(min_length=2, max_length=100)
    student_email: str = Field(min_length=5, max_length=150)
    staff_id: str
    purpose: str = Field(min_length=3, max_length=500)
    appointment_date: date
    appointment_time: time


# Verify login token
def get_current_staff(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        staff_id = payload.get("sub")

        if not staff_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid login token"
            )

        return staff_id

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired login token"
        )


@app.get("/")
def home():
    return {"message": "Marauders Map API is running!"}


# Staff login
@app.post("/login")
def staff_login(login: LoginRequest):
    staff_id = login.staff_id.strip().upper()

    connection = get_db_connection()

    staff = connection.execute(
        """
        SELECT staff_id, name, password_hash
        FROM staff
        WHERE staff_id = ?
        """,
        (staff_id,)
    ).fetchone()

    connection.close()

    if (
        staff is None
        or not staff["password_hash"]
        or not password_hash.verify(
            login.password,
            staff["password_hash"]
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect Staff ID or password"
        )

    expiry = datetime.now(timezone.utc) + timedelta(
        minutes=TOKEN_EXPIRY_MINUTES
    )

    token = jwt.encode(
        {
            "sub": staff_id,
            "exp": expiry
        },
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return {
        "message": "Login successful",
        "staff_id": staff_id,
        "name": staff["name"],
        "access_token": token,
        "token_type": "bearer"
    }


# Get all staff and their availability
@app.get("/staff")
def get_staff():
    connection = get_db_connection()

    rows = connection.execute("""
        SELECT
            staff.staff_id,
            staff.name,
            staff.department,
            staff.designation,
            staff.office_location,
            availability.status,
            availability.updated_at,
            availability.expires_at
        FROM staff
        LEFT JOIN staff_availability AS availability
        ON staff.staff_id = availability.staff_id
    """).fetchall()

    connection.close()

    current_time = datetime.now(timezone.utc)
    staff_members = []

    for row in rows:
        staff = dict(row)

        if staff["expires_at"]:
            expiry = datetime.fromisoformat(staff["expires_at"])

            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)

            if expiry <= current_time:
                staff["status"] = "Unknown"
        else:
            staff["status"] = "Unknown"

        staff_members.append(staff)

    return staff_members


# Update logged-in staff availability
@app.post("/staff/{staff_id}/availability")
def update_availability(
    staff_id: str,
    update: AvailabilityUpdate,
    current_staff: str = Depends(get_current_staff)
):
    staff_id = staff_id.strip().upper()

    if staff_id != current_staff:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own availability"
        )

    connection = get_db_connection()

    staff = connection.execute(
        "SELECT staff_id FROM staff WHERE staff_id = ?",
        (staff_id,)
    ).fetchone()

    if staff is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Staff member not found"
        )

    current_time = datetime.now(timezone.utc)

    expiry_time = current_time + timedelta(
        minutes=update.expires_in_minutes
    )

    connection.execute("""
        INSERT INTO staff_availability
        (staff_id, status, updated_at, expires_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(staff_id) DO UPDATE SET
            status = excluded.status,
            updated_at = excluded.updated_at,
            expires_at = excluded.expires_at
    """, (
        staff_id,
        update.status,
        current_time.isoformat(),
        expiry_time.isoformat()
    ))

    connection.commit()
    connection.close()

    return {
        "message": "Availability updated successfully",
        "staff_id": staff_id,
        "status": update.status,
        "expires_at": expiry_time.isoformat()
    }


# Book a student appointment
@app.post("/appointments")
def book_appointment(appointment: AppointmentRequest):

    connection = get_db_connection()

    staff_id = appointment.staff_id.strip().upper()

    staff = connection.execute(
        "SELECT staff_id FROM staff WHERE staff_id = ?",
        (staff_id,)
    ).fetchone()

    if staff is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Staff member not found"
        )

    appointment_date = appointment.appointment_date
    appointment_time = appointment.appointment_time

    if appointment_date < date.today():
        connection.close()
        raise HTTPException(
            status_code=400,
            detail="Appointment date cannot be in the past"
        )

    if (
        appointment_date == date.today()
        and appointment_time <= datetime.now().time()
    ):
        connection.close()
        raise HTTPException(
            status_code=400,
            detail="Appointment time must be in the future"
        )

    cursor = connection.execute("""
        INSERT INTO appointments (
            student_name,
            student_email,
            staff_id,
            purpose,
            appointment_date,
            appointment_time,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        appointment.student_name.strip(),
        appointment.student_email.strip(),
        staff_id,
        appointment.purpose.strip(),
        appointment_date.isoformat(),
        appointment_time.strftime("%H:%M"),
        datetime.now(timezone.utc).isoformat()
    ))

    appointment_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return {
        "message": "Appointment request submitted successfully!",
        "appointment_id": appointment_id,
        "staff_id": staff_id,
        "status": "Pending"
    }


# Get appointments for the logged-in staff member
@app.get("/staff/appointments")
def get_staff_appointments(
    current_staff: str = Depends(get_current_staff)
):
    connection = get_db_connection()

    appointments = connection.execute("""
        SELECT *
        FROM appointments
        WHERE staff_id = ?
        ORDER BY appointment_date, appointment_time
    """, (current_staff,)).fetchall()

    connection.close()

    return [dict(row) for row in appointments]
