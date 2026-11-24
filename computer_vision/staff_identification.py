
import cv2
import sqlite3
import zxingcpp

# Connect to database
connection = sqlite3.connect("database/marauders_map.db")
cursor = connection.cursor()

# Start webcam
camera = cv2.VideoCapture(0)

last_staff_id = None

print("MARAUDERS MAP - STAFF IDENTIFICATION")
print("Show a QR code or barcode to the camera.")
print("Press Q to exit.")

while True:
    success, frame = camera.read()

    if not success:
        print("Unable to access camera!")
        break

    detected_id = None
    code_type = None

    # Convert frame to grayscale
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Enlarge frame for better barcode detection
    processed = cv2.resize(
        gray,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC
    )

    # Detect QR codes and barcodes
    results = zxingcpp.read_barcodes(processed)

    if results:
        result = results[0]
        detected_id = result.text
        code_type = str(result.format)

    # Search staff database
    if detected_id:
        if detected_id != last_staff_id:
            last_staff_id = detected_id

            print("\nCode Type:", code_type)
            print("Scanned ID:", detected_id)

            cursor.execute(
                "SELECT * FROM staff WHERE staff_id = ?",
                (detected_id,)
            )

            staff = cursor.fetchone()

            if staff:
                print("\n--- STAFF IDENTIFIED ---")
                print("Name:", staff[1])
                print("Department:", staff[2])
                print("Designation:", staff[3])
                print("Office:", staff[4])
            else:
                print("Staff ID not found in database!")

        cv2.putText(
            frame,
            "ID: " + detected_id,
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2
        )
    else:
        last_staff_id = None

    cv2.imshow("Marauders Map - Staff Identification", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
connection.close()
cv2.destroyAllWindows()
