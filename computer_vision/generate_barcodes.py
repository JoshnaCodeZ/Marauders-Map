
import barcode
from barcode.writer import ImageWriter

# Generate Code 128 barcode
staff_id = "STAFF001"

code128 = barcode.get(
    "code128",
    staff_id,
    writer=ImageWriter()
)

filename = code128.save("staff_code128")

print("Code 128 barcode generated!")
print("Saved as:", filename)
