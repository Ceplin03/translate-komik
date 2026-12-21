# 🎨 Auto Comic Translator (Cloud-Assisted Manhwa)

Penerjemah komik otomatis berbasis **Cloud-Assisted (Opsi B)** yang dioptimalkan secara khusus untuk PC dengan spesifikasi hemat resource (seperti Intel Core i5-3570, RAM 12 GB DDR3, AMD RX 460).

![Auto Comic Translator Studio Preview](docs/screenshots/preview.png)

---

## ⚡ Mengapa Cloud-Assisted?
* **Zero GPU VRAM Bottleneck**: Tidak memerlukan NVIDIA CUDA atau VRAM besar. RX 460 dan CPU Anda tidak akan kepanasan/OOM.
* **Kecepatan Tinggi**: Deteksi balon teks, ekstraksi teks Korea (OCR), dan terjemahan ke Bahasa Indonesia ditangani langsung oleh **Gemini Multimodal Vision API** dalam 1–2 detik per halaman.
* **Smart Gutter Slicer**: Memotong webtoon/manhwa strip panjang secara cerdas di celah putih/kosong antar panel (bukan potongan statis) agar balon teks tidak terbelah dua.
* **Auto-Typesetting & Inpaint**: Membersihkan balon teks menggunakan OpenCV Telea dan menempelkan teks terjemahan dengan auto-fit font dinamis via Pillow.

---

## 🚀 Cara Menjalankan

### 1. Masuk ke Virtual Environment
Buka terminal PowerShell di folder proyek ini (`E:\Folder-Project\translate-komik`), lalu aktifkan environment:
```powershell
.venv\Scripts\Activate.ps1
```

### 2. Jalankan Menu Interaktif
Cukup ketik:
```powershell
python main.py
```
Anda akan disuguhkan menu interaktif:
```text
=====================================================
🎨 AUTO COMIC TRANSLATOR (Cloud-Assisted Manhwa)
   PC Specs Optimized: i5-3570 | DDR3 | RX 460
   Backend: Gemini Multimodal Vision + Local Inpaint
=====================================================

Pilih aksi:
  1. Terjemahkan File Lokal atau Link URL (Gambar / Chapter Webtoon)
  2. Terjemahkan semua gambar di folder 'input/'
  3. Uji koneksi Gemini API
  4. Keluar
```
* **Bisa pakai file lokal**: Masukkan nama file (cth: `sample_manhwa.jpg` atau `input/chapter1.png`).
* **Bisa pakai Link URL langsung**: Cukup paste URL gambar (`https://.../strip.jpg`) ATAU tautan halaman chapter webtoon online (`https://.../read/chapter-1`). Sistem akan otomatis mengunduh seluruh panel lalu menerjemahkannya!

### 3. Menggunakan Argumen CLI Langsung
* Menerjemahkan dari link URL webtoon langsung:
  ```powershell
  python main.py --input "https://link-webtoon-atau-gambar.com/chapter-1"
  ```
* Menerjemahkan file lokal:
  ```powershell
  python main.py --input input/sample_manhwa.jpg
  ```
* Menerjemahkan 1 folder penuh lokal:
  ```powershell
  python main.py --input input/chapter_01/
  ```

Hasil terjemahan akan otomatis tersimpan di folder **`output/`**.

---

## ⚙️ Konfigurasi Tambahan
File `.env` sudah terkonfigurasi dengan API Key Anda. Jika ingin mengganti model atau bahasa sasaran, Anda bisa mengedit file `.env`:
```ini
GEMINI_API_KEY=your_gemini_api_key_here
MODEL_NAME=gemini-3.8-flash
TARGET_LANG=Indonesian
```

Jika ingin menggunakan font komik kustom (misal: *Anime Ace*, *CC Wild Words*, atau *Komika Axis*), cukup letakkan file `.ttf` tersebut ke dalam folder `fonts/comic.ttf`.
