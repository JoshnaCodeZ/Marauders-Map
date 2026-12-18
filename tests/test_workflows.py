import sqlite3
import tempfile
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import zxingcpp
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from backend import main as api
from computer_vision.person_detection import detect_people
from computer_vision.presence_monitor import match_staff_codes_to_people


class MaraudersMapWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_database = api.DATABASE
        api.DATABASE = Path(self.temp_dir.name) / "test.db"
        connection = sqlite3.connect(api.DATABASE)
        connection.execute("""
            CREATE TABLE staff (
                staff_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                designation TEXT NOT NULL,
                office_location TEXT,
                password_hash TEXT
            )
        """)
        connection.execute(
            "INSERT INTO staff VALUES (?, ?, ?, ?, ?, ?)",
            (
                "STAFF001",
                "Arun Kumar",
                "Computer Science",
                "Professor",
                "Block A",
                api.password_hash.hash("valid-password"),
            ),
        )
        connection.commit()
        connection.close()
        api.create_database_tables()

    def tearDown(self):
        api.DATABASE = self.previous_database
        self.temp_dir.cleanup()

    def test_staff_code_matches_only_one_detected_person(self):
        barcode = SimpleNamespace(
            text="staff001",
            position=SimpleNamespace(
                top_left=SimpleNamespace(x=20, y=20),
                top_right=SimpleNamespace(x=40, y=20),
                bottom_left=SimpleNamespace(x=20, y=40),
                bottom_right=SimpleNamespace(x=40, y=40),
            ),
        )
        boxes = [(0, 0, 100, 100)]
        self.assertEqual(
            match_staff_codes_to_people(boxes, [barcode], {"STAFF001"}),
            {"STAFF001"},
        )
        self.assertEqual(
            match_staff_codes_to_people([], [barcode], {"STAFF001"}),
            set(),
        )
        self.assertEqual(
            match_staff_codes_to_people(
                [(0, 0, 100, 100), (10, 10, 80, 80)],
                [barcode],
                {"STAFF001"},
            ),
            set(),
        )
        self.assertEqual(
            match_staff_codes_to_people(boxes, [barcode], {"STAFF002"}),
            set(),
        )

    def test_qr_and_barcode_samples_decode_staff_id(self):
        for filename in ("staff_qr.png", "staff_code128.png"):
            image = cv2.imread(str(Path(__file__).resolve().parents[1] / filename))
            self.assertIsNotNone(image)
            self.assertEqual(
                [code.text for code in zxingcpp.read_barcodes(image)],
                ["STAFF001"],
            )

    def test_empty_frame_does_not_create_presence(self):
        boxes, _ = detect_people(np.zeros((240, 320, 3), dtype=np.uint8))
        self.assertEqual(len(boxes), 0)
        self.assertEqual(match_staff_codes_to_people(boxes, [], {"STAFF001"}), set())
        self.assertEqual(api.get_staff()[0]["status"], "Unknown")

    def test_detection_sets_expiring_availability_and_expiry_marks_unavailable(self):
        self.assertTrue(api.record_detected_presence("staff001"))
        member = api.get_staff()[0]
        self.assertEqual(member["status"], "Available")
        self.assertEqual(member["source"], "vision")

        connection = api.get_db_connection()
        expired = datetime.now(timezone.utc) - timedelta(minutes=31)
        connection.execute(
            "UPDATE staff_availability SET updated_at = ?, expires_at = ?",
            (expired.isoformat(), expired.isoformat()),
        )
        connection.commit()
        connection.close()
        member = api.get_staff()[0]
        self.assertEqual(member["status"], "Unavailable")

    def test_active_manual_busy_status_is_not_overridden_by_detection(self):
        api.update_availability(
            "STAFF001",
            api.AvailabilityUpdate(status="Busy", expires_in_minutes=60),
            current_staff="STAFF001",
        )
        self.assertFalse(api.record_detected_presence("STAFF001"))
        self.assertEqual(api.get_staff()[0]["status"], "Busy")

    def test_booking_confirmation_status_and_staff_decision(self):
        appointment_date = date.today() + timedelta(days=1)
        booking = api.AppointmentRequest(
            student_name="Student Example",
            student_email="student@example.edu",
            staff_id="staff001",
            purpose="Project discussion",
            appointment_date=appointment_date,
            appointment_time=time(10, 30),
        )
        confirmation = api.book_appointment(booking)
        appointment_id = confirmation["appointment_id"]
        self.assertEqual(confirmation["status"], "Pending")
        self.assertEqual(
            api.get_student_appointment(appointment_id, "STUDENT@example.edu")["status"],
            "Pending",
        )
        self.assertEqual(len(api.get_staff_appointments("STAFF001")), 1)

        decision = api.decide_appointment(
            appointment_id,
            api.AppointmentDecision(status="Accepted"),
            current_staff="STAFF001",
        )
        self.assertEqual(decision["status"], "Accepted")
        self.assertEqual(
            api.get_student_appointment(appointment_id, "student@example.edu")["status"],
            "Accepted",
        )
        with self.assertRaises(HTTPException) as error:
            api.get_student_appointment(appointment_id, "other@example.edu")
        self.assertEqual(error.exception.status_code, 404)

    def test_staff_logout_revokes_the_token(self):
        login = api.staff_login(api.LoginRequest(
            staff_id="staff001",
            password="valid-password",
        ))
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=login["access_token"],
        )
        self.assertEqual(api.get_current_staff(credentials), "STAFF001")
        api.staff_logout(credentials, "STAFF001")
        with self.assertRaises(HTTPException) as error:
            api.get_current_staff(credentials)
        self.assertEqual(error.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
