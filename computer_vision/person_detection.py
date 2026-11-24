
import cv2

# Load the pre-trained HOG person detector
hog = cv2.HOGDescriptor()
hog.setSVMDetector(
    cv2.HOGDescriptor_getDefaultPeopleDetector()
)

# Open your laptop webcam
camera = cv2.VideoCapture("videos/sample_video.mp4")

if not camera.isOpened():
    print("Unable to access camera!")
    exit()

print("Person detection started!")
print("Press Q to quit.")

while True:
    ret, frame = camera.read()

    if not ret:
        print("Unable to read camera.")
        break

    # Detect people
    boxes, weights = hog.detectMultiScale(
        frame,
        winStride=(8, 8),
        padding=(4, 4),
        scale=1.05
    )

    # Draw rectangles around detected people
    for (x, y, w, h) in boxes:
        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            (0, 255, 0),
            2
        )

        cv2.putText(
            frame,
            "Person Detected",
            (x, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2
        )

    cv2.imshow("Marauders Map - Person Detection", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
cv2.destroyAllWindows()
