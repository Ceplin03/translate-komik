import numpy as np
from PIL import Image
from typing import List, Tuple
from config.settings import (
    TARGET_SLICE_HEIGHT,
    MIN_SLICE_HEIGHT,
    MAX_SLICE_HEIGHT,
    GUTTER_VARIANCE_THRESHOLD,
)


class SmartSlicer:
    """
    Intelligent gutter-aware slicer for long-strip Manhwa/Webtoons.
    Detects panel separation gutters (white or solid color rows) to avoid
    cutting dialogue bubbles or artwork in half.
    """

    @staticmethod
    def find_cut_points(img: Image.Image) -> List[int]:
        width, height = img.size
        if height <= MAX_SLICE_HEIGHT:
            return [0, height]

        # Convert to grayscale numpy array for fast row variance calculation
        gray = np.array(img.convert("L"))
        cut_points = [0]
        current_y = 0

        while current_y < height:
            remaining = height - current_y
            if remaining <= MAX_SLICE_HEIGHT:
                cut_points.append(height)
                break

            search_start = current_y + MIN_SLICE_HEIGHT
            search_end = min(current_y + MAX_SLICE_HEIGHT, height)

            # Analyze row variance in the candidate window
            window_slice = gray[search_start:search_end, :]
            row_std = np.std(window_slice, axis=1)

            # Look for empty gutters (low standard deviation / solid colors)
            gutter_indices = np.where(row_std < GUTTER_VARIANCE_THRESHOLD)[0]

            if len(gutter_indices) > 0:
                # Find the center of the largest contiguous gutter run
                # Group contiguous indices
                diffs = np.diff(gutter_indices)
                splits = np.where(diffs > 1)[0] + 1
                groups = np.split(gutter_indices, splits)
                
                # Pick the widest gutter group
                largest_group = max(groups, key=len)
                best_cut_relative = int(np.median(largest_group))
                best_cut = search_start + best_cut_relative
            else:
                # Fallback: pick the row with absolute minimum variance
                best_cut_relative = int(np.argmin(row_std))
                best_cut = search_start + best_cut_relative

            cut_points.append(best_cut)
            current_y = best_cut

        return cut_points

    @staticmethod
    def slice_image(img: Image.Image) -> List[Tuple[Image.Image, int, int]]:
        """
        Slices an image into smart gutter-based chunks.
        Returns a list of tuples: (slice_image, start_y, end_y)
        """
        cut_points = SmartSlicer.find_cut_points(img)
        slices = []
        for i in range(len(cut_points) - 1):
            y1 = cut_points[i]
            y2 = cut_points[i + 1]
            crop_box = (0, y1, img.width, y2)
            slice_img = img.crop(crop_box)
            slices.append((slice_img, y1, y2))
        return slices

    @staticmethod
    def stitch_images(slices: List[Image.Image]) -> Image.Image:
        """
        Seamlessly reassembles sliced images back into a single long strip.
        """
        if not slices:
            raise ValueError("No slices provided for stitching")

        width = slices[0].width
        total_height = sum(s.height for s in slices)

        stitched = Image.new("RGB", (width, total_height))
        current_y = 0
        for s in slices:
            stitched.paste(s, (0, current_y))
            current_y += s.height

        return stitched
