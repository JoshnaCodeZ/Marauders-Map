
import cv2
import numpy as np
from math import hypot

# HOG human detector
hog = cv2.HOGDescriptor()
hog.setSVMDetector(
    cv2.HOGDescriptor_getDefaultPeopleDetector()
)

# Open recorded video
video = cv2.VideoCapture("videos/sample_video.mp4")

if not video.isOpened():
    print("Unable to open video!")
    exit()

# Tracking variables
objects = {}
disappeared = {}
next_id = 0
max_disappeared = 20

while True:
    ret, frame = video.read()

    if not ret:
        break

    # Detect people
    boxes, weights = hog.detectMultiScale(
        frame,
        winStride=(8, 8),
        padding=(4, 4),
        scale=1.05
    )

    detections = []

    for (x, y, w, h) in boxes:
        center = (int(x + w / 2), int(y + h / 2))
        detections.append(center)

        cv2.rectangle(
            frame, (x, y), (x + w, y + h),
            (0, 255, 0), 2
        )

    # Assign tracking IDs
    if len(detections) == 0:
        for object_id in list(objects.keys()):
            disappeared[object_id] += 1

            if disappeared[object_id] > max_disappeared:
                del objects[object_id]
                del disappeared[object_id]

    else:
        if len(objects) == 0:
            for center in detections:
                objects[next_id] = center
                disappeared[next_id] = 0
                next_id += 1

        else:
            object_ids = list(objects.keys())
            object_centers = list(objects.values())

            distances = []

            for old_center in object_centers:
                row = []

                for new_center in detections:
                    distance = hypot(
                        old_center[0] - new_center[0],
                        old_center[1] - new_center[1]
                    )
                    row.append(distance)

                distances.append(row)

            used_objects = set()
            used_detections = set()

            matches = []

            for i in range(len(object_centers)):
                for j in range(len(detections)):
                    matches.append(
                        (distances[i][j], i, j)
                    )

            matches.sort()

            for distance, i, j in matches:
                if i in used_objects or j in used_detections:
                    continue

                if distance > 100:
                    continue

                object_id = object_ids[i]
                objects[object_id] = detections[j]
                disappeared[object_id] = 0

                used_objects.add(i)
                used_detections.add(j)

            for i, object_id in enumerate(object_ids):
                if i not in used_objects:
                    disappeared[object_id] += 1

                    if disappeared[object_id] > max_disappeared:
                        del objects[object_id]
                        del disappeared[object_id]

            for j, center in enumerate(detections):
                if j not in used_detections:
                    objects[next_id] = center
                    disappeared[next_id] = 0
                    next_id += 1

    # Display tracking IDs
    for object_id, center in objects.items():
        if disappeared[object_id] == 0:
            cv2.circle(
                frame, center, 5, (255, 0, 0), -1
            )

            cv2.putText(
                frame,
                f"Person ID: {object_id}",
                (center[0] - 30, center[1] - 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 0, 255),
                2
            )

    cv2.imshow("Marauders Map - Person Tracking", frame)

    if cv2.waitKey(30) & 0xFF == ord("q"):
        break

video.release()
cv2.destroyAllWindows()
print("Tracking completed!")
