import argparse

import cv2


def create_person_detector():
    detector = cv2.HOGDescriptor()
    detector.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    return detector


def detect_people(frame, detector=None):
    if detector is None:
        detector = create_person_detector()
    return detector.detectMultiScale(
        frame,
        winStride=(8, 8),
        padding=(4, 4),
        scale=1.05,
    )


def _video_source(value: str):
    return int(value) if value.isdecimal() else value


def run(source) -> int:
    camera = cv2.VideoCapture(source)
    if not camera.isOpened():
        camera.release()
        print(f"Unable to open camera or video source: {source}")
        return 1

    detector = create_person_detector()
    print("Person detection started. Press Q to quit.")
    try:
        while True:
            success, frame = camera.read()
            if not success:
                print("Camera/video frame unavailable.")
                break

            boxes, _ = detect_people(frame, detector)
            for x, y, width, height in boxes:
                cv2.rectangle(
                    frame,
                    (x, y),
                    (x + width, y + height),
                    (0, 255, 0),
                    2,
                )
                cv2.putText(
                    frame,
                    "Person detected",
                    (x, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )
            cv2.imshow("Marauders Map - Person Detection", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        camera.release()
        cv2.destroyAllWindows()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the HOG person detector.")
    parser.add_argument("--source", default="0", help="Camera index or video file path")
    args = parser.parse_args()
    return run(_video_source(args.source))


if __name__ == "__main__":
    raise SystemExit(main())
