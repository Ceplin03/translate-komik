import cv2
import numpy as np
from PIL import Image
from typing import List, Tuple
from core.gemini_engine import ComicTextBox
from config.settings import BUBBLE_PADDING, INPAINT_RADIUS


class BubbleCleaner:
    """
    High-speed local bubble cleaning and inpainting.
    Uses adaptive thresholding to isolate Korean characters within the detected
    bounding box, then applies OpenCV Telea inpainting or intelligent solid fill.
    Super lightweight and runs in milliseconds on CPU.
    """

    @staticmethod
    def denormalize_box(
        box_2d: List[int], img_width: int, img_height: int
    ) -> Tuple[int, int, int, int]:
        ymin, xmin, ymax, xmax = box_2d
        x1 = max(0, int((xmin / 1000.0) * img_width) - BUBBLE_PADDING)
        y1 = max(0, int((ymin / 1000.0) * img_height) - BUBBLE_PADDING)
        x2 = min(img_width, int((xmax / 1000.0) * img_width) + BUBBLE_PADDING)
        y2 = min(img_height, int((ymax / 1000.0) * img_height) + BUBBLE_PADDING)
        return x1, y1, x2, y2

    @classmethod
    def clean_page(
        cls, image: Image.Image, boxes: List[ComicTextBox]
    ) -> Image.Image:
        """
        Cleans all detected text bubbles on the image slice.
        """
        if not boxes:
            return image

        # Convert PIL Image to OpenCV BGR format
        cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        h, w = cv_img.shape[:2]

        # Create a full-page inpainting mask (initially 0 / black)
        full_mask = np.zeros((h, w), dtype=np.uint8)

        for item in boxes:
            x1, y1, x2, y2 = cls.denormalize_box(item.box_2d, w, h)
            if x2 <= x1 or y2 <= y1:
                continue

            roi = cv_img[y1:y2, x1:x2]
            gray_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)

            if item.background_color == "white":
                # For white bubbles: dark characters against light background
                # Text pixels are darker than background
                # Use Otsu or adaptive thresholding
                _, text_mask = cv2.threshold(
                    gray_roi, 190, 255, cv2.THRESH_BINARY_INV
                )
            elif item.background_color == "black":
                # For black bubbles: light text against dark background
                _, text_mask = cv2.threshold(
                    gray_roi, 80, 255, cv2.THRESH_BINARY
                )
            else:
                # General case: Otsu threshold
                _, text_mask = cv2.threshold(
                    gray_roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
                )

            # Dilate text mask slightly to cover font anti-aliasing edges
            kernel = np.ones((3, 3), np.uint8)
            dilated_mask = cv2.dilate(text_mask, kernel, iterations=1)

            # Insert into full page mask
            full_mask[y1:y2, x1:x2] = np.maximum(
                full_mask[y1:y2, x1:x2], dilated_mask
            )

        # Apply Fast Telea Inpainting across all marked text regions at once
        cleaned_cv = cv2.inpaint(
            cv_img, full_mask, inpaintRadius=INPAINT_RADIUS, flags=cv2.INPAINT_TELEA
        )

        # Convert back to PIL RGB Image
        cleaned_rgb = cv2.cvtColor(cleaned_cv, cv2.COLOR_BGR2RGB)
        return Image.fromarray(cleaned_rgb)
