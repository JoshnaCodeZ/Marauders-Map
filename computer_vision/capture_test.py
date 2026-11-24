
import cv2

camera = cv2.VideoCapture(0)

while True:
    success, frame = camera.read()

    if not success:
        print("Camera error!")
        break

    cv2.imshow("Camera Test", frame)

    if cv2.waitKey(1) & 0xFF == ord('s'):
        cv2.imwrite("barcode_camera_test.png", frame)
        print("Image saved successfully!")
        break

camera.release()
cv2.destroyAllWindows()
