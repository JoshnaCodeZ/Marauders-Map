
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from pwdlib import PasswordHash
from pathlib import Path
from datetime import datetime, timedelta, timezone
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

# Development secret: replace with a private environment secret
SECRET_KEY = "development-secret-change-before-deployment"
ALGORITHM = "HS256"
TOKEN_EXPIRY_MINUTES = 60

password_hash = PasswordHash.recommended()
security = HTTPBearer()


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# Create availability table
@app.on_event("startup")
def create_availability_table():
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

    connection.commit()
    connection.close()


# Request models
class LoginRequest(BaseModel):
    staff_id: str
    password: str


class AvailabilityUpdate(BaseModel):
    status: Literal["Available", "Busy", "Unavailable"]
    expires_in_minutes: int = Field(default=60, ge=1, le=480)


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


# Update only the logged-in staff member's availability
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
