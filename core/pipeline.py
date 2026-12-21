import os
import time
import shutil
import zipfile
from pathlib import Path
from typing import List, Optional
import cv2
import numpy as np
from PIL import Image
from tqdm import tqdm

from config.settings import (
    INPUT_DIR,
    OUTPUT_DIR,
    TEMP_DIR,
    MAX_SLICE_HEIGHT,
)
from core.slicer import SmartSlicer
from core.gemini_engine import GeminiComicEngine
from core.cleaner import BubbleCleaner
from core.typesetter import SmartTypesetter


def has_potential_dialogue(image: Image.Image) -> bool:
    cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape

    _, white_mask = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)
    cnts_w, _ = cv2.findContours(white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in cnts_w:
        x, y, bw, bh = cv2.boundingRect(cnt)
        area = bw * bh
        if 35 < bw < w * 0.9 and 25 < bh < h * 0.75 and area > 1200:
            roi = gray[y:y+bh, x:x+bw]
            edges = cv2.Canny(roi, 70, 160)
            density = np.count_nonzero(edges) / area
            if 0.012 < density < 0.40:
                return True

    _, dark_mask = cv2.threshold(gray, 50, 255, cv2.THRESH_BINARY_INV)
    cnts_d, _ = cv2.findContours(dark_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in cnts_d:
        x, y, bw, bh = cv2.boundingRect(cnt)
        area = bw * bh
        if 35 < bw < w * 0.9 and 25 < bh < h * 0.75 and area > 1200:
            roi = gray[y:y+bh, x:x+bw]
            edges = cv2.Canny(roi, 70, 160)
            density = np.count_nonzero(edges) / area
            if 0.012 < density < 0.40:
                return True

    return False


class ComicTranslationPipeline:
    """
    Main orchestrator for Cloud-Assisted comic translation.
    1. Slices webtoon images at empty panel gutters.
    2. Sends slices to Gemini 1.5 Flash for Multimodal OCR + Translation.
    3. Fast inpainting & bubble cleaning on CPU via OpenCV Telea.
    4. Auto-fits translated Indonesian text via Pillow FreeType.
    5. Reassembles slices into seamless long strips and exports to output.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.gemini_engine = GeminiComicEngine(api_key=api_key)
        self.cleaner = BubbleCleaner()
        self.typesetter = SmartTypesetter()

    def process_single_image(
        self,
        image_path: Path,
        output_dir: Path = OUTPUT_DIR,
        re_stitch_webtoon: bool = True,
        progress_callback = None,
        cancel_check = None,
        skip_no_text: bool = True,
    ) -> Path:
        if cancel_check and cancel_check():
            raise InterruptedError("Dibatalkan pengguna.")

        print(f"\n📖 Memproses: {image_path.name}")
        if progress_callback:
            progress_callback("loading", 0, 100, f"Membuka file {image_path.name}...")

        output_dir.mkdir(parents=True, exist_ok=True)
        stem = image_path.stem
        output_file = output_dir / f"{stem}_id.jpg"

        img = Image.open(image_path).convert("RGB")
        w, h = img.size

        is_long_strip = h > MAX_SLICE_HEIGHT

        if not is_long_strip and skip_no_text:
            if not has_potential_dialogue(img):
                print(f"  ⏭️ [Skip] Tidak terdeteksi balon teks pada panel ini. Menghemat kuota & CPU...")
                shutil.copy2(image_path, output_file)
                if progress_callback:
                    progress_callback("done", 100, 100, f"Dilewati (tanpa teks): {output_file.name}")
                return output_file

        if is_long_strip:
            if progress_callback:
                progress_callback("slicing", 5, 100, f"Memotong webtoon panjang ({w}x{h}px)...")
            print(f"  ⚡ Terdeteksi webtoon strip panjang ({w}x{h}px). Memotong dengan Smart Gutter Slicer...")
            slices = SmartSlicer.slice_image(img)
            print(f"  ✂️ Berhasil dipotong menjadi {len(slices)} potongan rapi antar-panel.")
        else:
            slices = [(img, 0, h)]

        total_slices = len(slices)
        translated_slices = []

        for idx, (slice_img, y1, y2) in enumerate(slices):
            if cancel_check and cancel_check():
                raise InterruptedError("Dibatalkan pengguna saat proses slice.")

            prefix = f"  [Slice {idx+1}/{total_slices}]" if is_long_strip else "  [Halaman]"

            if is_long_strip and skip_no_text and not has_potential_dialogue(slice_img):
                print(f"{prefix} ⏭️ Tidak terdeteksi balon teks pada potongan ini (lewati Gemini & Typeset).")
                translated_slices.append(slice_img)
                continue

            print(f"{prefix} Menganalisis balon teks & menerjemahkan via Gemini Cloud...")

            pct = int(10 + ((idx / total_slices) * 80))
            if progress_callback:
                progress_callback(
                    "translating",
                    pct,
                    100,
                    f"Slice {idx+1}/{total_slices}: Deteksi & Translasi Gemini..."
                )

            try:
                analysis = self.gemini_engine.analyze_and_translate(slice_img)
                box_count = len(analysis.items)
                print(f"{prefix} Ditemukan {box_count} balon teks.")

                if box_count == 0 and not is_long_strip:
                    print(f"  ⏭️ [Skip] Gemini mengonfirmasi 0 balon teks. Menyimpan gambar asli langsung...")
                    shutil.copy2(image_path, output_file)
                    if progress_callback:
                        progress_callback("done", 100, 100, f"Selesai (tanpa teks): {output_file.name}")
                    return output_file

                if box_count > 0:
                    if progress_callback:
                        progress_callback(
                            "cleaning",
                            pct + 2,
                            100,
                            f"Slice {idx+1}/{total_slices}: Membersihkan {box_count} balon teks..."
                        )
                    print(f"{prefix} Membersihkan balon teks...")
                    cleaned_img = self.cleaner.clean_page(slice_img, analysis.items)

                    if progress_callback:
                        progress_callback(
                            "typesetting",
                            pct + 4,
                            100,
                            f"Slice {idx+1}/{total_slices}: Typesetting dialog Bahasa Indonesia..."
                        )
                    print(f"{prefix} Menempelkan teks Bahasa Indonesia...")
                    final_slice = self.typesetter.typeset_page(
                        cleaned_img, analysis.items
                    )
                else:
                    final_slice = slice_img

                translated_slices.append(final_slice)

                if idx < len(slices) - 1:
                    time.sleep(1.2)

            except Exception as e:
                print(f"  ❌ Gagal memproses {prefix}: {e}")
                translated_slices.append(slice_img)

        output_dir.mkdir(parents=True, exist_ok=True)
        stem = image_path.stem

        if progress_callback:
            progress_callback("stitching", 92, 100, "Menyimpan dan merapikan hasil akhir...")

        if is_long_strip and re_stitch_webtoon:
            print("  🧩 Menggabungkan kembali potongan menjadi 1 gambar webtoon utuh...")
            final_image = SmartSlicer.stitch_images(translated_slices)
            output_file = output_dir / f"{stem}_id.jpg"
            final_image.save(output_file, format="JPEG", quality=92)
            print(f"  ✅ Selesai! Disimpan ke: {output_file}")
            if progress_callback:
                progress_callback("done", 100, 100, f"Selesai! Disimpan ke {output_file.name}")
            return output_file
        elif is_long_strip and not re_stitch_webtoon:
            # Save individual slices
            slice_folder = output_dir / f"{stem}_id_slices"
            slice_folder.mkdir(exist_ok=True)
            for idx, s in enumerate(translated_slices):
                s.save(slice_folder / f"slice_{idx+1:03d}.jpg", quality=92)
            print(f"  ✅ Selesai! Disimpan ke folder: {slice_folder}")
            if progress_callback:
                progress_callback("done", 100, 100, f"Selesai! Disimpan ke folder {slice_folder.name}")
            return slice_folder
        else:
            output_file = output_dir / f"{stem}_id.jpg"
            translated_slices[0].save(output_file, format="JPEG", quality=92)
            print(f"  ✅ Selesai! Disimpan ke: {output_file}")
            if progress_callback:
                progress_callback("done", 100, 100, f"Selesai! Disimpan ke {output_file.name}")
            return output_file

    def process_folder(
        self,
        folder_path: Path,
        output_dir: Path = OUTPUT_DIR,
        progress_callback = None,
        cancel_check = None,
    ):
        """
        Translates all comic images inside a folder.
        """
        valid_extensions = {".png", ".jpg", ".jpeg", ".webp"}
        files = sorted(
            [f for f in folder_path.iterdir() if f.suffix.lower() in valid_extensions]
        )

        if not files:
            print(f"⚠️ Tidak ditemukan gambar di: {folder_path}")
            if progress_callback:
                progress_callback("error", 0, 100, "Tidak ada file gambar di folder tersebut.")
            return

        print(f"\n📚 Ditemukan {len(files)} gambar di {folder_path.name}")
        total_files = len(files)
        for idx, file in enumerate(tqdm(files, desc="Progress Chapter")):
            if cancel_check and cancel_check():
                raise InterruptedError("Dibatalkan pengguna saat memproses folder.")
            if progress_callback:
                file_pct = int((idx / total_files) * 100)
                progress_callback(
                    "batch",
                    file_pct,
                    100,
                    f"File {idx+1}/{total_files}: {file.name}..."
                )
            self.process_single_image(
                file,
                output_dir=output_dir,
                progress_callback=progress_callback,
                cancel_check=cancel_check,
            )

        if progress_callback:
            progress_callback("done", 100, 100, f"Semua {total_files} gambar chapter selesai!")

    def create_cbz(self, image_folder: Path, output_cbz_path: Path):
        """
        Bundles translated comic images into a .cbz archive for comic readers.
        """
        valid_extensions = {".png", ".jpg", ".jpeg", ".webp"}
        images = sorted(
            [f for f in image_folder.iterdir() if f.suffix.lower() in valid_extensions]
        )
        with zipfile.ZipFile(output_cbz_path, "w", zipfile.ZIP_DEFLATED) as cbz:
            for img in images:
                cbz.write(img, arcname=img.name)
        print(f"📦 Arsip CBZ berhasil dibuat: {output_cbz_path}")
