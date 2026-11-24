
import qrcode

staff_id = "STAFF001"

qr = qrcode.make(staff_id)

qr.save("staff_qr.png")

print("Staff QR code generated successfully!")
