
import cv2
import sqlite3

# Connect to database
connection = sqlite3.connect("database/marauders_map.db")
cursor = connection.cursor()

# Initialize webcam
camera = cv2.VideoCapture(0)

detector = cv2.QRCodeDetector()

print("Marauders Map QR Scanner Started!")
print("Show a staff QR code to the camera.")
print("Press Q to exit.")

last_staff_id = None

while True:
    success, frame = camera.read()

    if not success:
        print("Unable to access camera!")
        break

    data, points, _ = detector.detectAndDecode(frame)

    if data:
        if points is not None:
            points = points.astype(int)
            cv2.polylines(
                frame, [points], True, (0, 255, 0), 3
            )

        if data != last_staff_id:
            last_staff_id = data

            cursor.execute(
                "SELECT * FROM staff WHERE staff_id = ?",
                (data,)
            )

            staff = cursor.fetchone()

            if staff:
                print("\n--- STAFF IDENTIFIED ---")
                print("ID:", staff[0])
                print("Name:", staff[1])
                print("Department:", staff[2])
                print("Designation:", staff[3])
                print("Office:", staff[4])
            else:
                print("Unknown Staff ID:", data)

        cv2.putText(
            frame,
            "QR: " + data,
            (30, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2
        )

    cv2.imshow("Marauders Map - Live QR Scanner", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
connection.close()
cv2.destroyAllWindows()
