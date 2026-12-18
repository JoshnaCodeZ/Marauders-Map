import argparse
import time
from typing import Iterable

import cv2
import zxingcpp

from backend.main import get_db_connection, record_detected_presence

PRESENCE_REFRESH_SECONDS = 60


def _barcode_center(barcode) -> tuple[float, float]:
    corners = (
        barcode.position.top_left,
        barcode.position.top_right,
        barcode.position.bottom_left,
        barcode.position.bottom_right,
    )
    return (
        sum(point.x for point in corners) / len(corners),
        sum(point.y for point in corners) / len(corners),
    )


def match_staff_codes_to_people(
    boxes: Iterable[tuple[int, int, int, int]],
    barcodes: Iterable,
    known_staff_ids: set[str],
) -> set[str]:
    """Only match a known staff code when its center is inside one person box."""
    people = list(boxes)
    if not people:
        return set()

    matches: set[str] = set()
    for barcode in barcodes:
        staff_id = barcode.text.strip().upper()
        if staff_id not in known_staff_ids:
            continue

        center_x, center_y = _barcode_center(barcode)
        containing_people = [
            (x, y, width, height)
            for x, y, width, height in people
            if x <= center_x <= x + width and y <= center_y <= y + height
        ]
        if len(containing_people) == 1:
            matches.add(staff_id)
    return matches


def _known_staff_ids() -> set[str]:
    connection = get_db_connection()
    try:
        rows = connection.execute("SELECT staff_id FROM staff").fetchall()
        return {row["staff_id"].strip().upper() for row in rows}
    finally:
        connection.close()


def _video_source(value: str):
    return int(value) if value.isdecimal() else value


def run(source, show_window: bool = True) -> int:
    known_staff_ids = _known_staff_ids()
    if not known_staff_ids:
        print("No staff records found. Initialize the database before scanning.")
        return 1

    camera = cv2.VideoCapture(source)
    if not camera.isOpened():
        camera.release()
        print(f"Unable to open camera or video source: {source}")
        return 1

    detector = cv2.HOGDescriptor()
    detector.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    last_recorded: dict[str, float] = {}
    print("Presence monitor running. Show a staff QR/barcode while in view; press Q to exit.")
    print("No detection does not immediately change status; presence expires after 30 minutes.")

    try:
        while True:
            success, frame = camera.read()
            if not success:
                print("Camera/video frame unavailable; leaving existing statuses unchanged.")
                break

            boxes, _ = detector.detectMultiScale(
                frame,
                winStride=(8, 8),
                padding=(4, 4),
                scale=1.05,
            )
            barcodes = zxingcpp.read_barcodes(frame)
            matched_ids = match_staff_codes_to_people(
                boxes,
                barcodes,
                known_staff_ids,
            )
            now = time.monotonic()

            for staff_id in matched_ids:
                if now - last_recorded.get(staff_id, 0) < PRESENCE_REFRESH_SECONDS:
                    continue
                if record_detected_presence(staff_id):
                    print(f"Verified presence: {staff_id}")
                else:
                    print(f"Presence seen; active manual status retained: {staff_id}")
                last_recorded[staff_id] = now

            if show_window:
                for x, y, width, height in boxes:
                    cv2.rectangle(
                        frame,
                        (x, y),
                        (x + width, y + height),
                        (0, 200, 0),
                        2,
                    )
                label = (
                    "Verified: " + ", ".join(sorted(matched_ids))
                    if matched_ids
                    else "No matched staff code/person"
                )
                cv2.putText(
                    frame,
                    label,
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 200, 0) if matched_ids else (0, 180, 255),
                    2,
                )
                cv2.imshow("Marauders Map - Staff Presence", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        camera.release()
        if show_window:
            cv2.destroyAllWindows()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Mark a staff member available after a human and their code are matched."
    )
    parser.add_argument(
        "--source",
        default="0",
        help="Camera index (default 0) or video file path",
    )
    parser.add_argument(
        "--no-display",
        action="store_true",
        help="Process frames without opening an OpenCV window",
    )
    args = parser.parse_args()
    return run(_video_source(args.source), show_window=not args.no_display)


if __name__ == "__main__":
    raise SystemExit(main())
