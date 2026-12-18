from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta, timezone
import os
from pathlib import Path
import secrets
import sqlite3
from typing import Literal

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from pwdlib import PasswordHash

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE = BASE_DIR / "database" / "marauders_map.db"
SECRET_KEY = os.getenv("MARAUDERS_SECRET_KEY") or secrets.token_urlsafe(32)
ALGORITHM = "HS256"
TOKEN_EXPIRY_MINUTES = 60
PRESENCE_VALIDITY_MINUTES = 30

password_hash = PasswordHash.recommended()
security = HTTPBearer()


def get_db_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_database_tables() -> None:
    connection = get_db_connection()
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS staff_availability (
                staff_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'manual',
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
        connection.execute("""
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                token_id TEXT PRIMARY KEY,
                expires_at TEXT NOT NULL
            )
        """)
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(staff_availability)")
        }
        if "source" not in columns:
            connection.execute(
                "ALTER TABLE staff_availability "
                "ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'"
            )
        connection.execute(
            "DELETE FROM revoked_tokens WHERE expires_at <= ?",
            (datetime.now(timezone.utc).isoformat(),),
        )
        connection.commit()
    finally:
        connection.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_database_tables()
    yield


app = FastAPI(title="Marauders Map API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("MARAUDERS_CORS_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


class AppointmentDecision(BaseModel):
    status: Literal["Accepted", "Rejected"]


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def get_current_staff(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.InvalidTokenError as error:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired login token",
        ) from error

    staff_id = payload.get("sub")
    token_id = payload.get("jti")
    if not staff_id or not token_id:
        raise HTTPException(status_code=401, detail="Invalid login token")

    connection = get_db_connection()
    try:
        revoked = connection.execute(
            "SELECT 1 FROM revoked_tokens WHERE token_id = ?",
            (token_id,),
        ).fetchone()
    finally:
        connection.close()
    if revoked:
        raise HTTPException(status_code=401, detail="Login session has ended")
    return str(staff_id).upper()


def record_detected_presence(staff_id: str) -> bool:
    """Record a verified camera sighting without overriding active staff intent."""
    staff_id = staff_id.strip().upper()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=PRESENCE_VALIDITY_MINUTES)
    connection = get_db_connection()
    try:
        staff = connection.execute(
            "SELECT 1 FROM staff WHERE staff_id = ?",
            (staff_id,),
        ).fetchone()
        if staff is None:
            raise ValueError(f"Unknown staff ID: {staff_id}")

        current = connection.execute(
            "SELECT status, source, expires_at FROM staff_availability "
            "WHERE staff_id = ?",
            (staff_id,),
        ).fetchone()
        if (
            current
            and current["source"] == "manual"
            and current["status"] in ("Busy", "Unavailable")
            and _parse_utc(current["expires_at"]) > now
        ):
            return False

        connection.execute("""
            INSERT INTO staff_availability
                (staff_id, status, updated_at, expires_at, source)
            VALUES (?, 'Available', ?, ?, 'vision')
            ON CONFLICT(staff_id) DO UPDATE SET
                status = 'Available',
                updated_at = excluded.updated_at,
                expires_at = excluded.expires_at,
                source = 'vision'
        """, (staff_id, now.isoformat(), expires_at.isoformat()))
        connection.commit()
        return True
    finally:
        connection.close()


@app.get("/")
def home():
    return {"message": "Marauders Map API is running!"}


@app.post("/login")
def staff_login(login: LoginRequest):
    staff_id = login.staff_id.strip().upper()
    connection = get_db_connection()
    try:
        staff = connection.execute(
            "SELECT staff_id, name, password_hash FROM staff WHERE staff_id = ?",
            (staff_id,),
        ).fetchone()
    finally:
        connection.close()

    if (
        staff is None
        or not staff["password_hash"]
        or not password_hash.verify(login.password, staff["password_hash"])
    ):
        raise HTTPException(status_code=401, detail="Incorrect Staff ID or password")

    expiry = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRY_MINUTES)
    token = jwt.encode(
        {
            "sub": staff_id,
            "jti": secrets.token_urlsafe(24),
            "exp": expiry,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    return {
        "message": "Login successful",
        "staff_id": staff_id,
        "name": staff["name"],
        "access_token": token,
        "token_type": "bearer",
    }


@app.post("/logout")
def staff_logout(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_staff: str = Depends(get_current_staff),
):
    payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    token_id = payload["jti"]
    expires_at = datetime.fromtimestamp(payload["exp"], timezone.utc).isoformat()
    connection = get_db_connection()
    try:
        connection.execute(
            "INSERT OR IGNORE INTO revoked_tokens (token_id, expires_at) VALUES (?, ?)",
            (token_id, expires_at),
        )
        connection.commit()
    finally:
        connection.close()
    return {"message": f"Logged out {current_staff} successfully"}


@app.get("/staff")
def get_staff():
    connection = get_db_connection()
    try:
        rows = connection.execute("""
            SELECT staff.staff_id, staff.name, staff.department,
                   staff.designation, staff.office_location,
                   availability.status, availability.updated_at,
                   availability.expires_at, availability.source
            FROM staff
            LEFT JOIN staff_availability AS availability
                ON staff.staff_id = availability.staff_id
            ORDER BY staff.name
        """).fetchall()
    finally:
        connection.close()

    now = datetime.now(timezone.utc)
    staff_members = []
    for row in rows:
        staff = dict(row)
        if not staff["expires_at"]:
            staff["status"] = "Unknown"
        elif _parse_utc(staff["expires_at"]) <= now:
            staff["status"] = "Unavailable"
        staff_members.append(staff)
    return staff_members


@app.get("/staff/me")
def get_my_profile(current_staff: str = Depends(get_current_staff)):
    connection = get_db_connection()
    try:
        staff = connection.execute(
            "SELECT staff_id, name, department, designation, office_location "
            "FROM staff WHERE staff_id = ?",
            (current_staff,),
        ).fetchone()
    finally:
        connection.close()
    if staff is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    return dict(staff)


@app.post("/staff/{staff_id}/availability")
def update_availability(
    staff_id: str,
    update: AvailabilityUpdate,
    current_staff: str = Depends(get_current_staff),
):
    staff_id = staff_id.strip().upper()
    if staff_id != current_staff:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own availability",
        )

    now = datetime.now(timezone.utc)
    expiry_time = now + timedelta(minutes=update.expires_in_minutes)
    connection = get_db_connection()
    try:
        staff = connection.execute(
            "SELECT 1 FROM staff WHERE staff_id = ?",
            (staff_id,),
        ).fetchone()
        if staff is None:
            raise HTTPException(status_code=404, detail="Staff member not found")
        connection.execute("""
            INSERT INTO staff_availability
                (staff_id, status, updated_at, expires_at, source)
            VALUES (?, ?, ?, ?, 'manual')
            ON CONFLICT(staff_id) DO UPDATE SET
                status = excluded.status,
                updated_at = excluded.updated_at,
                expires_at = excluded.expires_at,
                source = 'manual'
        """, (staff_id, update.status, now.isoformat(), expiry_time.isoformat()))
        connection.commit()
    finally:
        connection.close()
    return {
        "message": "Availability updated successfully",
        "staff_id": staff_id,
        "status": update.status,
        "updated_at": now.isoformat(),
        "expires_at": expiry_time.isoformat(),
    }


@app.post("/appointments")
def book_appointment(appointment: AppointmentRequest):
    staff_id = appointment.staff_id.strip().upper()
    today = date.today()
    if appointment.appointment_date < today:
        raise HTTPException(status_code=400, detail="Appointment date cannot be in the past")
    if (
        appointment.appointment_date == today
        and appointment.appointment_time <= datetime.now().time()
    ):
        raise HTTPException(status_code=400, detail="Appointment time must be in the future")

    connection = get_db_connection()
    try:
        staff = connection.execute(
            "SELECT 1 FROM staff WHERE staff_id = ?",
            (staff_id,),
        ).fetchone()
        if staff is None:
            raise HTTPException(status_code=404, detail="Staff member not found")
        cursor = connection.execute("""
            INSERT INTO appointments (
                student_name, student_email, staff_id, purpose,
                appointment_date, appointment_time, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            appointment.student_name.strip(),
            appointment.student_email.strip(),
            staff_id,
            appointment.purpose.strip(),
            appointment.appointment_date.isoformat(),
            appointment.appointment_time.strftime("%H:%M"),
            datetime.now(timezone.utc).isoformat(),
        ))
        appointment_id = cursor.lastrowid
        connection.commit()
    finally:
        connection.close()

    return {
        "message": "Appointment request submitted successfully!",
        "appointment_id": appointment_id,
        "staff_id": staff_id,
        "status": "Pending",
    }


@app.get("/appointments/{appointment_id}")
def get_student_appointment(appointment_id: int, student_email: str):
    connection = get_db_connection()
    try:
        appointment = connection.execute(
            "SELECT appointment_id, student_name, student_email, staff_id, purpose, "
            "appointment_date, appointment_time, status, created_at "
            "FROM appointments WHERE appointment_id = ?",
            (appointment_id,),
        ).fetchone()
    finally:
        connection.close()
    if (
        appointment is None
        or appointment["student_email"].strip().casefold()
        != student_email.strip().casefold()
    ):
        raise HTTPException(status_code=404, detail="Appointment not found")
    return dict(appointment)


@app.get("/staff/appointments")
def get_staff_appointments(current_staff: str = Depends(get_current_staff)):
    connection = get_db_connection()
    try:
        appointments = connection.execute("""
            SELECT appointment_id, student_name, student_email, staff_id,
                   purpose, appointment_date, appointment_time, status, created_at
            FROM appointments
            WHERE staff_id = ?
            ORDER BY appointment_date, appointment_time, appointment_id
        """, (current_staff,)).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in appointments]


@app.post("/staff/appointments/{appointment_id}/decision")
def decide_appointment(
    appointment_id: int,
    decision: AppointmentDecision,
    current_staff: str = Depends(get_current_staff),
):
    connection = get_db_connection()
    try:
        appointment = connection.execute(
            "SELECT staff_id, status FROM appointments WHERE appointment_id = ?",
            (appointment_id,),
        ).fetchone()
        if appointment is None or appointment["staff_id"] != current_staff:
            raise HTTPException(status_code=404, detail="Appointment not found")
        if appointment["status"] != "Pending":
            raise HTTPException(
                status_code=409,
                detail="Only pending appointments can be decided",
            )
        connection.execute(
            "UPDATE appointments SET status = ? WHERE appointment_id = ?",
            (decision.status, appointment_id),
        )
        connection.commit()
    finally:
        connection.close()
    return {
        "message": f"Appointment {decision.status.lower()}",
        "appointment_id": appointment_id,
        "status": decision.status,
    }
