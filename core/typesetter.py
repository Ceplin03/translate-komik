import os
from PIL import Image, ImageDraw, ImageFont
from typing import List, Tuple
from core.gemini_engine import ComicTextBox
from config.settings import (
    FONT_PATH,
    MIN_FONT_SIZE,
    MAX_FONT_SIZE,
    DEFAULT_LINE_SPACING,
)


class SmartTypesetter:
    """
    Intelligent typesetting engine for comic dialog.
    - Auto-scales font size to fit inside speech bubbles.
    - Word-wraps text according to bubble geometry (oval/diamond for speech, rectangle for narration).
    - Center-aligns dialogue and applies readability strokes.
    """

    def __init__(self, font_path: str = str(FONT_PATH)):
        self.font_path = font_path
        self._ensure_font()

    def _ensure_font(self):
        # If custom font doesn't exist, search for Windows system comic/clean fonts
        if not os.path.exists(self.font_path):
            windows_candidates = [
                r"C:\Windows\Fonts\comic.ttf",
                r"C:\Windows\Fonts\segoeui.ttf",
                r"C:\Windows\Fonts\arialbd.ttf",
                r"C:\Windows\Fonts\arial.ttf",
            ]
            for candidate in windows_candidates:
                if os.path.exists(candidate):
                    self.font_path = candidate
                    return

    def get_font(self, size: int) -> ImageFont.FreeTypeFont:
        try:
            return ImageFont.truetype(self.font_path, size)
        except Exception:
            return ImageFont.load_default()

    def wrap_text(
        self, text: str, font: ImageFont.FreeTypeFont, max_width: int
    ) -> List[str]:
        """
        Wraps text into lines such that each line does not exceed max_width.
        """
        words = text.split()
        if not words:
            return []

        lines = []
        current_line = []

        for word in words:
            test_line = " ".join(current_line + [word])
            # getbbox returns (left, top, right, bottom)
            bbox = font.getbbox(test_line)
            w = bbox[2] - bbox[0]
            if w <= max_width:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(" ".join(current_line))
                    current_line = [word]
                else:
                    lines.append(word)
                    current_line = []

        if current_line:
            lines.append(" ".join(current_line))

        return lines

    def calculate_text_block_size(
        self, lines: List[str], font: ImageFont.FreeTypeFont, line_spacing: float
    ) -> Tuple[int, int, List[int]]:
        """
        Returns (max_line_width, total_height, individual_line_heights)
        """
        max_w = 0
        total_h = 0
        line_heights = []

        for line in lines:
            bbox = font.getbbox(line)
            w = bbox[2] - bbox[0]
            h = bbox[3] - bbox[1]
            max_w = max(max_w, w)
            line_heights.append(h)

        if lines:
            base_h = sum(line_heights)
            extra_spacing = int(
                (line_spacing - 1.0) * sum(line_heights) / len(lines) * (len(lines) - 1)
            )
            total_h = base_h + max(0, extra_spacing)

        return max_w, total_h, line_heights

    def fit_text_to_bubble(
        self, text: str, bubble_w: int, bubble_h: int, is_oval: bool
    ) -> Tuple[ImageFont.FreeTypeFont, List[str], int, int]:
        """
        Finds the optimal font size and wrapped lines to fit inside the bubble geometry.
        """
        # Usable padding ratio
        padding_w = 0.82 if is_oval else 0.88
        padding_h = 0.80 if is_oval else 0.85

        max_usable_w = int(bubble_w * padding_w)
        max_usable_h = int(bubble_h * padding_h)

        best_font = self.get_font(MIN_FONT_SIZE)
        best_lines = [text]
        best_w = 0
        best_h = 0

        # Search for best font size from MAX to MIN
        for size in range(MAX_FONT_SIZE, MIN_FONT_SIZE - 1, -2):
            font = self.get_font(size)
            lines = self.wrap_text(text, font, max_usable_w)
            w, h, _ = self.calculate_text_block_size(lines, font, DEFAULT_LINE_SPACING)

            if w <= max_usable_w and h <= max_usable_h:
                return font, lines, w, h
            best_font = font
            best_lines = lines
            best_w = w
            best_h = h

        return best_font, best_lines, best_w, best_h

    def typeset_page(
        self, image: Image.Image, boxes: List[ComicTextBox]
    ) -> Image.Image:
        """
        Renders Indonesian translated text into the cleaned bubbles on the page.
        """
        if not boxes:
            return image

        img = image.copy()
        draw = ImageDraw.Draw(img)
        w, h = img.size

        for item in boxes:
            if not item.translated_text:
                continue

            ymin, xmin, ymax, xmax = item.box_2d
            x1 = int((xmin / 1000.0) * w)
            y1 = int((ymin / 1000.0) * h)
            x2 = int((xmax / 1000.0) * w)
            y2 = int((ymax / 1000.0) * h)

            bubble_w = max(10, x2 - x1)
            bubble_h = max(10, y2 - y1)
            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2

            is_oval = item.bubble_type in ("dialogue", "thought")

            # Fit text dynamically
            font, lines, text_w, text_h = self.fit_text_to_bubble(
                item.translated_text, bubble_w, bubble_h, is_oval
            )

            # Determine text & stroke colors
            if item.background_color == "black":
                text_color = (255, 255, 255)
                stroke_color = (0, 0, 0)
                stroke_width = 1
            else:
                text_color = (20, 20, 20)
                stroke_color = (255, 255, 255)
                stroke_width = 1

            # Start Y position for vertical centering
            current_y = center_y - (text_h // 2)

            for line in lines:
                bbox = font.getbbox(line)
                line_w = bbox[2] - bbox[0]
                line_h = bbox[3] - bbox[1]
                line_x = center_x - (line_w // 2)

                draw.text(
                    (line_x, current_y),
                    line,
                    font=font,
                    fill=text_color,
                    stroke_fill=stroke_color,
                    stroke_width=stroke_width,
                )
                current_y += int(line_h * DEFAULT_LINE_SPACING)

        return img
