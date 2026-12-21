import sys
import argparse
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from config.settings import INPUT_DIR, OUTPUT_DIR, GEMINI_API_KEY, DEFAULT_MODEL
from core.pipeline import ComicTranslationPipeline
from core.downloader import ComicDownloader


def print_banner():
    print("""
=====================================================
🎨 AUTO COMIC TRANSLATOR (Cloud-Assisted Manhwa)
   PC Specs Optimized: i5-3570 | DDR3 | RX 460
   Backend: Gemini Multimodal Vision + Local Inpaint
   Support: File Lokal & Link URL Webtoon Otomatis
=====================================================
    """)


def check_api_key():
    if not GEMINI_API_KEY or GEMINI_API_KEY.startswith("your_"):
        print("❌ Error: GEMINI_API_KEY belum disetel di file .env!")
        print("Silakan buka file .env dan masukkan API Key Anda.")
        sys.exit(1)


def cli_on_cf_detected(url: str) -> bool:
    print("\n⚠️ Situs ini diproteksi oleh Cloudflare (Turnstile/Verification)!")
    ans = input("👉 Buka browser untuk ceklis Cloudflare secara manual? (Y/n): ").strip().lower()
    return ans != "n"


def handle_url_target(url: str, pipeline: ComicTranslationPipeline, output_dir: Path = OUTPUT_DIR):
    try:
        downloaded_paths = ComicDownloader.fetch_from_url(url, on_cf_detected=cli_on_cf_detected)
        if not downloaded_paths:
            print("❌ Tidak ada gambar yang berhasil diunduh dari URL tersebut.")
            return

        if len(downloaded_paths) == 1:
            pipeline.process_single_image(downloaded_paths[0], output_dir=output_dir)
        else:
            chapter_dir = downloaded_paths[0].parent
            pipeline.process_folder(chapter_dir, output_dir=output_dir / chapter_dir.name)
    except Exception as e:
        print(f"❌ Gagal memproses URL: {e}")


def handle_local_target(target_str: str, pipeline: ComicTranslationPipeline, output_dir: Path = OUTPUT_DIR):
    path = Path(target_str)
    if not path.exists():
        path = INPUT_DIR / target_str

    if path.is_file():
        pipeline.process_single_image(path, output_dir=output_dir)
    elif path.is_dir():
        pipeline.process_folder(path, output_dir=output_dir)
    else:
        print(f"❌ File/Folder tidak ditemukan: {target_str}")


def handle_input_target(target_str: str, pipeline: ComicTranslationPipeline, output_dir: Path = OUTPUT_DIR):
    target_str = target_str.strip().strip('"')
    if ComicDownloader.is_url(target_str):
        handle_url_target(target_str, pipeline, output_dir=output_dir)
    else:
        handle_local_target(target_str, pipeline, output_dir=output_dir)


def interactive_menu():
    print_banner()
    check_api_key()

    pipeline = ComicTranslationPipeline()

    while True:
        print("\nPilih opsi:")
        print("  1. [Opsi 1] Terjemahkan File/Folder Lokal yang sudah didownload")
        print("  2. [Opsi 2] Terjemahkan dari Link URL Komik/Webtoon (Auto & Manual Cloudflare)")
        print("  3. Terjemahkan semua gambar di folder 'input/' (Batch)")
        print("  4. Pengaturan Provider & Auto-Rollback Penerjemah")
        print("  5. Uji koneksi Gemini API")
        print("  6. Keluar")

        choice = input("\nMasukkan pilihan (1-6): ").strip()

        if choice == "1":
            user_input = input("\nMasukkan nama file atau folder di 'input/' (cth: chapter1.jpg atau chapter_01): ").strip()
            if not user_input:
                continue
            handle_local_target(user_input, pipeline)

        elif choice == "2":
            user_url = input("\nMasukkan Link URL Komik / Webtoon: ").strip()
            if not user_url:
                continue
            handle_url_target(user_url, pipeline)

        elif choice == "3":
            pipeline.process_folder(INPUT_DIR)

        elif choice == "4":
            from config import settings
            print("\n⚙️ PENGATURAN PROVIDER & AUTO-ROLLBACK PENERJEMAH:")
            print(f"   Provider Aktif Sekarang: '{settings.TRANSLATION_PROVIDER.upper()}'")
            print("   Pilihan Mode:")
            print("     [A] Auto Rollback (Gemini -> DeepL -> MyMemory Free) [Rekomendasi]")
            print("     [B] DeepL API Only")
            print("     [C] MyMemory Free API Only (Gratis Tanpa Key)")
            print("     [D] Gemini Multimodal Only")
            opt = input("\n   Pilih mode provider (A/B/C/D) atau Enter untuk batal: ").strip().upper()
            if opt == "A":
                settings.TRANSLATION_PROVIDER = "auto"
                print("   ✅ Provider diubah ke: AUTO ROLLBACK (Gemini -> DeepL -> MyMemory)")
            elif opt == "B":
                settings.TRANSLATION_PROVIDER = "deepl"
                print("   ✅ Provider diubah ke: DEEPL API")
            elif opt == "C":
                settings.TRANSLATION_PROVIDER = "mymemory"
                print("   ✅ Provider diubah ke: MYMEMORY FREE API")
            elif opt == "D":
                settings.TRANSLATION_PROVIDER = "gemini"
                print("   ✅ Provider diubah ke: GEMINI ONLY")

        elif choice == "5":
            print(f"\n🔄 Menguji koneksi ke Gemini API ({DEFAULT_MODEL})...")
            try:
                from PIL import Image, ImageDraw
                test_img = Image.new("RGB", (400, 200), color=(255, 255, 255))
                draw = ImageDraw.Draw(test_img)
                draw.rectangle([(50, 50), (350, 150)], outline=(0, 0, 0), width=2)
                draw.text((100, 90), "안녕 세상아", fill=(0, 0, 0))

                analysis = pipeline.gemini_engine.analyze_and_translate(test_img)
                print("✅ Koneksi API Berhasil!")
                print(f"   Model: {DEFAULT_MODEL}")
                print(f"   Hasil Deteksi & Translasi Uji: {analysis.items}")
            except Exception as e:
                print(f"❌ Uji API Gagal: {e}")

        elif choice == "6":
            print("Sampai jumpa!")
            break
        else:
            print("Pilihan tidak valid, silakan coba lagi.")


def main():
    parser = argparse.ArgumentParser(description="Auto Comic Translator (Cloud-Assisted)")
    parser.add_argument("--input", "-i", type=str, help="Path gambar/folder lokal ATAU link URL webtoon")
    parser.add_argument("--output", "-o", type=str, default=str(OUTPUT_DIR), help="Folder output hasil terjemahan")
    args = parser.parse_args()

    if args.input:
        print_banner()
        check_api_key()
        pipeline = ComicTranslationPipeline()
        handle_input_target(args.input, pipeline, output_dir=Path(args.output))
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
