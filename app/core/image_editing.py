from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


class UnsafeImageError(ValueError):
    pass


def validate_image_name(file_name: str) -> bool:
    return Path(file_name).suffix.lower() in SUPPORTED_IMAGE_SUFFIXES


def edit_product_image(
    source_path: Path,
    output_path: Path,
    product_type: str,
    style_prompt: str,
) -> None:
    image = Image.open(source_path).convert("RGB")
    if _contains_human_face(image):
        raise UnsafeImageError(
            "Görselde insan yüzü tespit edildi. Bu alan sadece ürün görselleri için kullanılabilir."
        )

    styled = _apply_style(image, style_prompt=style_prompt, product_type=product_type)
    final_image = _add_disclosure_tag(styled)
    final_image.save(output_path, format="PNG")


def _contains_human_face(image: Image.Image) -> bool:
    bgr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    faces = cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(40, 40),
    )
    return len(faces) > 0


def _apply_style(image: Image.Image, style_prompt: str, product_type: str) -> Image.Image:
    style = style_prompt.lower()
    edited = image

    base_contrast = 1.18
    base_sharpness = 1.12
    base_color = 1.08
    base_brightness = 1.03

    if "minimal" in style:
        base_color = 0.92
        base_contrast = 1.12
    elif "vintage" in style:
        base_color = 0.86
        base_brightness = 1.08
    elif "lüks" in style or "luxury" in style or "premium" in style:
        base_contrast = 1.25
        base_sharpness = 1.2
    elif "renkli" in style or "colorful" in style:
        base_color = 1.2

    if "takı" in product_type.lower() or "jewelry" in product_type.lower():
        base_sharpness += 0.08
        base_brightness += 0.03
    if "bardak" in product_type.lower() or "cup" in product_type.lower():
        base_contrast += 0.05

    edited = ImageEnhance.Contrast(edited).enhance(base_contrast)
    edited = ImageEnhance.Color(edited).enhance(base_color)
    edited = ImageEnhance.Sharpness(edited).enhance(base_sharpness)
    edited = ImageEnhance.Brightness(edited).enhance(base_brightness)

    return _soft_vignette(edited)


def _soft_vignette(image: Image.Image) -> Image.Image:
    width, height = image.size
    center_x, center_y = width / 2, height / 2
    max_distance = (center_x**2 + center_y**2) ** 0.5

    vignette = Image.new("L", (width, height), 0)
    pixels = vignette.load()

    for y in range(height):
        for x in range(width):
            dx = x - center_x
            dy = y - center_y
            distance = (dx**2 + dy**2) ** 0.5
            value = int(255 * (distance / max_distance) ** 1.7)
            pixels[x, y] = min(130, value)

    dark_layer = Image.new("RGB", (width, height), (0, 0, 0))
    return Image.composite(dark_layer, image, vignette)


def _add_disclosure_tag(image: Image.Image) -> Image.Image:
    edited = image.copy()
    draw = ImageDraw.Draw(edited)
    width, height = edited.size
    text = "AI Düzenleme"

    box_width = 150
    box_height = 28
    x1 = max(8, width - box_width - 8)
    y1 = max(8, height - box_height - 8)
    x2 = x1 + box_width
    y2 = y1 + box_height

    draw.rectangle((x1, y1, x2, y2), fill=(0, 0, 0))
    draw.text((x1 + 12, y1 + 7), text, fill=(255, 255, 255))
    return edited
