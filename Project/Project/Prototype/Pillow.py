
from PIL import Image

# Read original image
img = Image.open("template_original.png")

# Convert to Grayscale
gray = img.convert("L")

# Resize to 150x150
template = gray.resize(
    (150, 150),
    Image.Resampling.LANCZOS
)

# Save as PNG
template.save("Template.png")

# Display result
template.show()

# Print specifications
print("Size:", template.size)
print("Mode:", template.mode)
print("Format: PNG")
