
import cv2
import zxingcpp

image = cv2.imread("staff_code128.png")

if image is None:
    print("Barcode image not found!")
else:
    results = zxingcpp.read_barcodes(image)

    if results:
        for result in results:
            print("Barcode detected!")
            print("Type:", result.format)
            print("Data:", result.text)
    else:
        print("No barcode detected in image!")
