import os
import sys
import re
import io
import json
import time
import shutil
import base64
import zipfile
import threading
import urllib.parse
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Optional

import httpx
from dotenv import load_dotenv

# Ensure UTF-8 output on Windows
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
WEB_DIR = BASE_DIR / "web_gui"
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"

INPUT_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)

CANDIDATE_MODELS = [
    {"id": "gemini-3-flash-preview", "name": "Gemini 3 Flash Preview", "tier": "recommended", "desc": "Sangat cepat, multimodal vision, kuota aman"},
    {"id": "gemini-3.5-flash-lite", "name": "Gemini 3.5 Flash Lite", "tier": "recommended", "desc": "Ringan, responsif, batas rate limit tinggi"},
    {"id": "gemini-3.8-flash", "name": "Gemini 3.8 Flash", "tier": "latest", "desc": "Model multimodal flash generasi terbaru"},
    {"id": "gemini-3.1-flash-lite", "name": "Gemini 3.1 Flash Lite", "tier": "stable", "desc": "Cepat dan efisien untuk OCR & teks"},
    {"id": "gemini-3.7-flash", "name": "Gemini 3.7 Flash", "tier": "advanced", "desc": "Model penalaran canggih & akurat"},
    {"id": "gemini-3.5-flash", "name": "Gemini 3.5 Flash", "tier": "legacy", "desc": "Model lama (sering mencapai batas kuota 429)"},
    {"id": "gemini-3.6-flash", "name": "Gemini 3.6 Flash", "tier": "legacy", "desc": "Sering padat kuota (429)"},
]


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


def natural_sort_key(s: str) -> List[Any]:
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r"(\d+)", str(s))]


def read_env_data() -> Dict[str, Any]:
    """Reads and parses current .env configuration."""
    if not ENV_PATH.exists():
        return {
            "gemini_keys": [],
            "model_name": "gemini-3-flash-preview",
            "target_lang": "Indonesian",
            "translation_provider": "auto",
            "deepl_api_key": "",
        }

    load_dotenv(dotenv_path=ENV_PATH, override=True)
    raw_gemini = os.getenv("GEMINI_API_KEY", "")
    keys = [k.strip() for k in raw_gemini.split(",") if k.strip()]

    return {
        "gemini_keys": keys,
        "model_name": os.getenv("MODEL_NAME", "gemini-3-flash-preview"),
        "target_lang": os.getenv("TARGET_LANG", "Indonesian"),
        "translation_provider": os.getenv("TRANSLATION_PROVIDER", "auto").lower(),
        "deepl_api_key": os.getenv("DEEPL_API_KEY", ""),
    }


def write_env_data(data: Dict[str, Any]) -> bool:
    """Safely backs up and writes updated configuration to .env."""
    if ENV_PATH.exists():
        backup_path = BASE_DIR / ".env.bak"
        try:
            shutil.copy2(ENV_PATH, backup_path)
        except Exception:
            pass

    gemini_keys = data.get("gemini_keys", [])
    if isinstance(gemini_keys, list):
        gemini_str = ",".join([k.strip() for k in gemini_keys if k.strip()])
    else:
        gemini_str = str(gemini_keys).strip()

    model_name = data.get("model_name", "gemini-3-flash-preview").strip()
    target_lang = data.get("target_lang", "Indonesian").strip()
    provider = data.get("translation_provider", "auto").strip().lower()
    deepl_key = data.get("deepl_api_key", "").strip()

    content = f"""# Gemini API Keys (Mendukung multi-key dipisah koma untuk auto-rotation saat limit)
GEMINI_API_KEY={gemini_str}

# Model Gemini aktif (Rekomendasi: gemini-3-flash-preview, gemini-3.5-flash-lite, atau gemini-3.8-flash)
MODEL_NAME={model_name}

# Bahasa target terjemahan komik
TARGET_LANG={target_lang}

# Opsi Provider Penerjemah: "auto" (Rekomendasi: Gemini -> DeepL -> MyMemory), "gemini", "deepl", atau "mymemory"
TRANSLATION_PROVIDER={provider}

# DeepL API Key (Gratis 500.000 - 1.000.000 karakter/bulan)
DEEPL_API_KEY={deepl_key}
"""
    ENV_PATH.write_text(content, encoding="utf-8")
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    return True


# =====================================================================
# TRANSLATION BACKGROUND JOB MANAGER
# =====================================================================
class TranslationJobManager:
    def __init__(self):
        self._lock = threading.Lock()
        self.is_running = False
        self.progress = 0
        self.stage = "idle"
        self.status_message = "Siap untuk menerjemahkan"
        self.logs: List[Dict[str, str]] = []
        self.result_files: List[Dict[str, Any]] = []
        self.should_cancel = False
        self.start_time = 0.0
        self.current_filename = ""

    def add_log(self, message: str, level: str = "info"):
        timestamp = time.strftime("%H:%M:%S")
        with self._lock:
            self.logs.append({"time": timestamp, "level": level, "message": message})
            if len(self.logs) > 600:
                self.logs.pop(0)

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            elapsed = round(time.time() - self.start_time, 1) if (self.is_running and self.start_time > 0) else 0
            return {
                "is_running": self.is_running,
                "progress": self.progress,
                "stage": self.stage,
                "status_message": self.status_message,
                "current_filename": self.current_filename,
                "logs": list(self.logs),
                "result_files": list(self.result_files),
                "elapsed_sec": elapsed,
            }

    def cancel(self):
        with self._lock:
            if self.is_running:
                self.should_cancel = True
                self.status_message = "Membatalkan proses..."
        self.add_log("⚠️ Perintah pembatalan diterima, menunggu proses berhenti...", level="warn")

    def start_job(self, params: Dict[str, Any]) -> bool:
        with self._lock:
            if self.is_running:
                return False
            self.is_running = True
            self.should_cancel = False
            self.progress = 0
            self.stage = "starting"
            self.status_message = "Memulai inisialisasi pipeline..."
            self.logs = []
            self.result_files = []
            self.start_time = time.time()
            self.current_filename = params.get("target_value", "")

        thread = threading.Thread(target=self._run_worker, args=(params,), daemon=True)
        thread.start()
        return True

    def _run_worker(self, params: Dict[str, Any]):
        from core.pipeline import ComicTranslationPipeline
        from core.downloader import ComicDownloader

        target_type = params.get("target_type", "single")
        target_value = params.get("target_value", "")
        re_stitch = params.get("re_stitch", True)
        create_cbz = params.get("create_cbz", False)
        allow_manual_cf = params.get("allow_manual_cf", True)

        self.add_log(f"🎬 Memulai proses terjemahan (Mode: {target_type.upper()})...", level="info")

        def progress_cb(stage: str, current: int, total: int, message: str):
            with self._lock:
                self.stage = stage
                self.progress = current
                self.status_message = message
            lvl = "success" if stage == "done" else "info"
            self.add_log(message, level=lvl)

        def cancel_check() -> bool:
            with self._lock:
                return self.should_cancel

        def cf_status_cb(stage: str, message: str):
            if stage == "cloudflare_manual":
                self.add_log(f"⚠️ {message}", level="warn")
                with self._lock:
                    self.status_message = "Menunggu centang verifikasi Cloudflare di browser..."
            elif stage == "cloudflare_success":
                self.add_log(f"✅ {message}", level="success")
                with self._lock:
                    self.status_message = "Cloudflare lolos, melanjutkan proses unduh..."
            else:
                self.add_log(message, level="info")

        try:
            pipeline = ComicTranslationPipeline()

            if target_type == "url":
                url = target_value.strip()
                self.add_log(f"🌐 Menghubungi URL Webtoon: {url}", level="info")
                with self._lock:
                    self.stage = "downloading"
                    self.status_message = "Mengekstrak dan mengunduh gambar dari URL..."

                downloaded_paths = ComicDownloader.fetch_from_url(
                    url,
                    on_cf_detected=lambda u: allow_manual_cf,
                    status_callback=cf_status_cb,
                )
                if not downloaded_paths:
                    raise ValueError("Tidak ada gambar yang berhasil didownload dari URL tersebut.")

                if len(downloaded_paths) == 1:
                    out = pipeline.process_single_image(
                        downloaded_paths[0],
                        output_dir=OUTPUT_DIR,
                        re_stitch_webtoon=re_stitch,
                        progress_callback=progress_cb,
                        cancel_check=cancel_check,
                    )
                    self._record_result(out)
                else:
                    chapter_name = downloaded_paths[0].parent.name
                    out_dir = OUTPUT_DIR / chapter_name
                    pipeline.process_folder(
                        downloaded_paths[0].parent,
                        output_dir=out_dir,
                        progress_callback=progress_cb,
                        cancel_check=cancel_check,
                    )
                    if create_cbz:
                        cbz_path = OUTPUT_DIR / f"{chapter_name}.cbz"
                        pipeline.create_cbz(out_dir, cbz_path)
                        self._record_result(cbz_path)
                    self._scan_folder_results(out_dir)

            # Mode 2: Single Image
            elif target_type == "single":
                img_path = Path(target_value)
                if not img_path.is_absolute():
                    img_path = INPUT_DIR / target_value
                if not img_path.exists():
                    raise FileNotFoundError(f"File gambar tidak ditemukan: {target_value}")

                out = pipeline.process_single_image(
                    img_path,
                    output_dir=OUTPUT_DIR,
                    re_stitch_webtoon=re_stitch,
                    progress_callback=progress_cb,
                    cancel_check=cancel_check,
                )
                self._record_result(out)

            # Mode 3: All Images in input/
            elif target_type == "all_input":
                self.add_log(f"📚 Memproses semua gambar di folder: {INPUT_DIR.name}/", level="info")
                pipeline.process_folder(
                    INPUT_DIR,
                    output_dir=OUTPUT_DIR,
                    progress_callback=progress_cb,
                    cancel_check=cancel_check,
                )
                if create_cbz:
                    cbz_path = OUTPUT_DIR / "komik_chapter_terjemahan.cbz"
                    pipeline.create_cbz(OUTPUT_DIR, cbz_path)
                    self._record_result(cbz_path)
                self._scan_folder_results(OUTPUT_DIR)

            with self._lock:
                self.stage = "done"
                self.progress = 100
                self.status_message = "🎉 Seluruh proses penerjemahan selesai dengan sukses!"
            self.add_log("🎉 Seluruh gambar komik berhasil diterjemahkan & disimpan ke folder output/!", level="success")

        except InterruptedError:
            with self._lock:
                self.stage = "cancelled"
                self.status_message = "Proses dibatalkan oleh pengguna."
            self.add_log("⏹️ Proses terjemahan telah dihentikan.", level="warn")
        except Exception as e:
            with self._lock:
                self.stage = "error"
                self.status_message = f"Gagal: {str(e)}"
            self.add_log(f"❌ Error saat proses translate: {str(e)}", level="error")
        finally:
            with self._lock:
                self.is_running = False

    def _record_result(self, path: Path):
        if path and path.exists():
            with self._lock:
                try:
                    rel_p = path.relative_to(OUTPUT_DIR).as_posix()
                except Exception:
                    rel_p = path.name
                quoted_rel = urllib.parse.quote(rel_p, safe="/")
                self.result_files.append({
                    "name": path.name,
                    "path": str(path),
                    "size_bytes": path.stat().st_size if path.is_file() else 0,
                    "size_formatted": _format_size(path.stat().st_size) if path.is_file() else "Folder",
                    "url": f"/view/output/{quoted_rel}",
                    "is_dir": path.is_dir(),
                })

    def _scan_folder_results(self, folder: Path):
        if folder.exists():
            valid_ext = {".jpg", ".jpeg", ".png", ".webp", ".cbz"}
            for f in sorted(folder.iterdir(), reverse=True):
                if f.suffix.lower() in valid_ext:
                    self._record_result(f)


job_manager = TranslationJobManager()


# =====================================================================
# API CHECKERS (GEMINI, DEEPL, MYMEMORY)
# =====================================================================
def check_single_gemini_key(key: str, check_models: bool = False) -> Dict[str, Any]:
    clean_key = key.strip()
    if not clean_key or clean_key.startswith("your_"):
        return {
            "key": clean_key,
            "masked": clean_key[:8] + "..." if len(clean_key) > 8 else clean_key,
            "status": "not_configured",
            "message": "API key belum disetel",
            "latency_ms": 0,
            "models": {},
        }

    masked = (
        clean_key[:7] + "..." + clean_key[-4:]
        if len(clean_key) > 12
        else clean_key[:4] + "..."
    )

    t0 = time.time()
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={clean_key}"
        res = httpx.get(url, timeout=5.0)
        ping_latency = round((time.time() - t0) * 1000)

        if res.status_code == 400:
            return {
                "key": clean_key,
                "masked": masked,
                "status": "invalid",
                "message": "API Key tidak valid (400)",
                "latency_ms": ping_latency,
                "models": {},
            }
        elif res.status_code == 403:
            return {
                "key": clean_key,
                "masked": masked,
                "status": "forbidden",
                "message": "API Key ditolak / kuota habis (403)",
                "latency_ms": ping_latency,
                "models": {},
            }
        elif res.status_code != 200:
            return {
                "key": clean_key,
                "masked": masked,
                "status": "error",
                "message": f"HTTP {res.status_code}",
                "latency_ms": ping_latency,
                "models": {},
            }

    except Exception as e:
        return {
            "key": clean_key,
            "masked": masked,
            "status": "network_error",
            "message": f"Koneksi gagal: {str(e)[:50]}",
            "latency_ms": 0,
            "models": {},
        }

    models_result = {}
    if check_models:
        def test_model(m_info):
            mid = m_info["id"]
            m_url = f"https://generativelanguage.googleapis.com/v1beta/models/{mid}:generateContent?key={clean_key}"
            payload = {"contents": [{"parts": [{"text": "hi"}]}]}
            m_t0 = time.time()
            try:
                r = httpx.post(m_url, json=payload, timeout=4.0)
                m_lat = round((time.time() - m_t0) * 1000)
                if r.status_code == 200:
                    return mid, {"status": "available", "status_code": 200, "latency_ms": m_lat, "message": "Tersedia & Siap"}
                elif r.status_code == 429:
                    return mid, {"status": "quota_exceeded", "status_code": 429, "latency_ms": m_lat, "message": "Batas kuota/rate limit (429)"}
                elif r.status_code == 404:
                    return mid, {"status": "not_found", "status_code": 404, "latency_ms": m_lat, "message": "Model tidak tersedia (404)"}
                elif r.status_code == 503:
                    return mid, {"status": "busy", "status_code": 503, "latency_ms": m_lat, "message": "Server sibuk (503)"}
                else:
                    return mid, {"status": "error", "status_code": r.status_code, "latency_ms": m_lat, "message": f"HTTP {r.status_code}"}
            except Exception:
                return mid, {"status": "timeout", "status_code": 0, "latency_ms": 4000, "message": "Timeout / Padat"}

        with ThreadPoolExecutor(max_workers=7) as executor:
            futures = [executor.submit(test_model, m) for m in CANDIDATE_MODELS]
            for f in as_completed(futures):
                mid, res_dict = f.result()
                models_result[mid] = res_dict

    return {
        "key": clean_key,
        "masked": masked,
        "status": "active",
        "message": "Aktif (Koneksi Normal)",
        "latency_ms": ping_latency,
        "models": models_result,
    }


def check_deepl_status(deepl_key: str) -> Dict[str, Any]:
    clean_key = deepl_key.strip()
    if not clean_key or clean_key.startswith("your_"):
        return {
            "configured": False,
            "status": "not_configured",
            "message": "Belum dikonfigurasi di .env",
            "character_count": 0,
            "character_limit": 0,
            "remaining": 0,
            "percent_used": 0.0,
            "tier": "None",
        }

    masked = (
        clean_key[:8] + "..." + clean_key[-4:]
        if len(clean_key) > 12
        else clean_key[:4] + "..."
    )
    is_free = clean_key.endswith(":fx")
    endpoint = (
        "https://api-free.deepl.com/v2/usage"
        if is_free
        else "https://api.deepl.com/v2/usage"
    )
    t0 = time.time()
    try:
        r = httpx.get(
            endpoint,
            headers={"Authorization": f"DeepL-Auth-Key {clean_key}"},
            timeout=8.0,
        )
        latency = round((time.time() - t0) * 1000)
        if r.status_code == 200:
            data = r.json()
            used = data.get("character_count", 0)
            limit = data.get("character_limit", 1000000)
            remaining = max(0, limit - used)
            percent = round((used / limit * 100.0), 1) if limit > 0 else 0.0
            return {
                "configured": True,
                "status": "active",
                "message": f"Aktif & Normal ({remaining:,} karakter tersisa)",
                "latency_ms": latency,
                "character_count": used,
                "character_limit": limit,
                "remaining": remaining,
                "percent_used": percent,
                "tier": "DeepL Free API" if is_free else "DeepL Pro API",
                "masked": masked,
            }
        elif r.status_code == 403:
            return {
                "configured": True,
                "status": "forbidden",
                "message": "API Key salah / expired (403)",
                "latency_ms": latency,
                "character_count": 0,
                "character_limit": 0,
                "remaining": 0,
                "percent_used": 0.0,
                "tier": "DeepL Free" if is_free else "DeepL Pro",
                "masked": masked,
            }
        else:
            return {
                "configured": True,
                "status": "error",
                "message": f"HTTP {r.status_code}",
                "latency_ms": latency,
                "character_count": 0,
                "character_limit": 0,
                "remaining": 0,
                "percent_used": 0.0,
                "tier": "Unknown",
                "masked": masked,
            }
    except Exception as e:
        return {
            "configured": True,
            "status": "error",
            "message": f"Koneksi gagal: {str(e)[:50]}",
            "latency_ms": 0,
            "character_count": 0,
            "character_limit": 0,
            "remaining": 0,
            "percent_used": 0.0,
            "tier": "Unknown",
            "masked": masked,
        }


def check_mymemory_status() -> Dict[str, Any]:
    t0 = time.time()
    try:
        url = "https://api.mymemory.translated.net/get?q=Halo&langpair=id|en"
        r = httpx.get(url, timeout=6.0)
        latency = round((time.time() - t0) * 1000)
        if r.status_code == 200:
            return {
                "status": "active",
                "latency_ms": latency,
                "message": "Online & Siap Pakai (Gratis)",
                "daily_limit_info": "Batas ~50.000 karakter/hari",
            }
        return {
            "status": "limited",
            "latency_ms": latency,
            "message": f"HTTP {r.status_code}",
            "daily_limit_info": "Batas ~50.000 karakter/hari",
        }
    except Exception as e:
        return {
            "status": "error",
            "latency_ms": 0,
            "message": f"Koneksi gagal: {str(e)[:50]}",
            "daily_limit_info": "Batas ~50.000 karakter/hari",
        }


def perform_test_translation(text: str, provider: str, model_name: str, target_lang: str = "Indonesian") -> Dict[str, Any]:
    env = read_env_data()
    t0 = time.time()

    if provider == "deepl":
        deepl_key = env["deepl_api_key"]
        if not deepl_key:
            return {"success": False, "error": "DEEPL_API_KEY belum disetel di .env"}
        endpoint = "https://api-free.deepl.com/v2/translate" if deepl_key.endswith(":fx") else "https://api.deepl.com/v2/translate"
        try:
            target_code = "ID" if "indonesia" in target_lang.lower() else "EN"
            r = httpx.post(endpoint, headers={"Authorization": f"DeepL-Auth-Key {deepl_key}"}, data={"text": text, "target_lang": target_code}, timeout=10.0)
            lat = round((time.time() - t0) * 1000)
            if r.status_code == 200:
                trans = r.json()["translations"][0]["text"]
                return {"success": True, "provider": "DeepL API", "translated_text": trans, "latency_ms": lat}
            return {"success": False, "error": f"DeepL Error {r.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    elif provider == "mymemory":
        try:
            from urllib.parse import quote
            target_code = "id" if "indonesia" in target_lang.lower() else "en"
            url = f"https://api.mymemory.translated.net/get?q={quote(text)}&langpair=ko|{target_code}"
            r = httpx.get(url, timeout=10.0)
            lat = round((time.time() - t0) * 1000)
            if r.status_code == 200:
                data = r.json()
                trans = data.get("responseData", {}).get("translatedText", "")
                return {"success": True, "provider": "MyMemory Free API", "translated_text": trans, "latency_ms": lat}
            return {"success": False, "error": f"MyMemory Error {r.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    else:
        keys = env["gemini_keys"]
        if not keys:
            return {"success": False, "error": "Tidak ada GEMINI_API_KEY yang terdaftar di .env"}

        last_err = None
        for k in keys:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={k}"
            payload = {
                "contents": [{"parts": [{"text": f"Translate this dialogue into natural colloquial {target_lang}: \"{text}\". Return ONLY the translated sentence directly."}]}],
                "generationConfig": {"temperature": 0.2},
            }
            try:
                r = httpx.post(url, json=payload, timeout=12.0)
                lat = round((time.time() - t0) * 1000)
                if r.status_code == 200:
                    cand = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    return {"success": True, "provider": f"Gemini ({model_name})", "translated_text": cand, "latency_ms": lat}
                else:
                    last_err = f"HTTP {r.status_code}"
            except Exception as e:
                last_err = str(e)

        return {"success": False, "error": f"Semua key gagal: {last_err}"}


# =====================================================================
# HTTP REQUEST HANDLER
# =====================================================================
class ApiHandler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def _serve_file(self, filepath: Path, content_type: str):
        if not filepath.exists():
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")
            return
        content = filepath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _serve_media(self, filepath: Path, base_dir: Optional[Path] = None):
        if base_dir:
            try:
                resolved = filepath.resolve()
                if not resolved.is_relative_to(base_dir.resolve()):
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b"Forbidden")
                    return
            except Exception:
                self.send_response(400)
                self.end_headers()
                return

        if not filepath.exists() or filepath.is_dir():
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"File not found")
            return

        ext = filepath.suffix.lower()
        mime_map = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".cbz": "application/vnd.comicbook+zip",
            ".zip": "application/zip",
        }
        content_type = mime_map.get(ext, "application/octet-stream")
        content = filepath.read_bytes()

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def _send_json(self, data: Any, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._serve_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        elif path == "/style.css":
            self._serve_file(WEB_DIR / "style.css", "text/css; charset=utf-8")
        elif path == "/app.js":
            self._serve_file(WEB_DIR / "app.js", "application/javascript; charset=utf-8")
        elif path == "/api/env":
            data = read_env_data()
            data["candidate_models"] = CANDIDATE_MODELS
            self._send_json(data)
        elif path == "/api/translation/status":
            self._send_json(job_manager.get_status())
        elif path == "/api/output/chapters":
            valid_ext = {".png", ".jpg", ".jpeg", ".webp"}
            chapters = []
            if OUTPUT_DIR.exists():
                for p in sorted(OUTPUT_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                    if p.is_dir():
                        imgs = [x for x in p.iterdir() if x.is_file() and x.suffix.lower() in valid_ext]
                        imgs.sort(key=lambda x: natural_sort_key(x.name))
                        thumb = f"/view/output/{urllib.parse.quote(p.name)}/{urllib.parse.quote(imgs[0].name)}" if imgs else ""
                        chapters.append({
                            "name": p.name,
                            "panel_count": len(imgs),
                            "thumb_url": thumb,
                            "mtime": p.stat().st_mtime,
                        })
            self._send_json(chapters)
        elif path == "/api/output/chapter":
            query = urllib.parse.parse_qs(parsed.query)
            chapter_name = query.get("name", [""])[0].strip()
            if not chapter_name:
                self._send_json({"error": "Nama chapter harus disertakan"}, status=400)
                return
            folder = OUTPUT_DIR / chapter_name
            try:
                resolved = folder.resolve()
                if not resolved.is_relative_to(OUTPUT_DIR.resolve()) or not resolved.is_dir():
                    self._send_json({"error": "Chapter tidak ditemukan"}, status=404)
                    return
            except Exception:
                self._send_json({"error": "Path tidak valid"}, status=400)
                return

            valid_ext = {".png", ".jpg", ".jpeg", ".webp"}
            images = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in valid_ext]
            images.sort(key=lambda x: natural_sort_key(x.name))

            panels = []
            for img in images:
                panels.append({
                    "name": img.name,
                    "size_bytes": img.stat().st_size,
                    "size_formatted": _format_size(img.stat().st_size),
                    "url": f"/view/output/{urllib.parse.quote(chapter_name)}/{urllib.parse.quote(img.name)}",
                })

            self._send_json({
                "chapter": chapter_name,
                "total_panels": len(panels),
                "panels": panels,
            })
        elif path == "/api/output/chapter/download-zip":
            query = urllib.parse.parse_qs(parsed.query)
            chapter_name = query.get("name", [""])[0].strip()
            if not chapter_name:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Parameter 'name' diperlukan")
                return
            folder = OUTPUT_DIR / chapter_name
            try:
                resolved = folder.resolve()
                if not resolved.is_relative_to(OUTPUT_DIR.resolve()) or not resolved.is_dir():
                    self.send_response(404)
                    self.end_headers()
                    self.wfile.write(b"Chapter tidak ditemukan")
                    return
            except Exception:
                self.send_response(400)
                self.end_headers()
                return

            valid_ext = {".png", ".jpg", ".jpeg", ".webp"}
            images = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in valid_ext]
            images.sort(key=lambda x: natural_sort_key(x.name))

            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for img in images:
                    zf.write(img, arcname=img.name)
            zip_bytes = zip_buffer.getvalue()

            clean_filename = re.sub(r'[\\/*?:"<>|]', "_", chapter_name) or "chapter"
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{clean_filename}.zip"')
            self.send_header("Content-Length", str(len(zip_bytes)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(zip_bytes)
        elif path == "/api/files/input":
            # List files in input folder
            valid_ext = {".png", ".jpg", ".jpeg", ".webp"}
            items = []
            if INPUT_DIR.exists():
                for p in sorted(INPUT_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                    if p.is_file() and p.suffix.lower() in valid_ext:
                        items.append({
                            "name": p.name,
                            "size_bytes": p.stat().st_size,
                            "size_formatted": _format_size(p.stat().st_size),
                            "url": f"/view/input/{urllib.parse.quote(p.name)}",
                            "mtime": p.stat().st_mtime,
                        })
                    elif p.is_dir():
                        sub_count = len([x for x in p.iterdir() if x.suffix.lower() in valid_ext])
                        items.append({
                            "name": p.name,
                            "size_bytes": 0,
                            "size_formatted": f"{sub_count} panel",
                            "is_folder": True,
                            "url": "",
                            "mtime": p.stat().st_mtime,
                        })
            self._send_json(items)
        elif path == "/api/files/output":
            # List files in output folder
            valid_ext = {".png", ".jpg", ".jpeg", ".webp", ".cbz"}
            items = []
            if OUTPUT_DIR.exists():
                for p in sorted(OUTPUT_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                    if p.is_file() and p.suffix.lower() in valid_ext:
                        items.append({
                            "name": p.name,
                            "size_bytes": p.stat().st_size,
                            "size_formatted": _format_size(p.stat().st_size),
                            "url": f"/view/output/{urllib.parse.quote(p.name)}",
                            "mtime": p.stat().st_mtime,
                            "is_cbz": p.suffix.lower() == ".cbz",
                        })
                    elif p.is_dir():
                        sub_imgs = [x for x in p.iterdir() if x.is_file() and x.suffix.lower() in valid_ext]
                        sub_imgs.sort(key=lambda x: natural_sort_key(x.name))
                        sub_count = len(sub_imgs)
                        thumb = f"/view/output/{urllib.parse.quote(p.name)}/{urllib.parse.quote(sub_imgs[0].name)}" if sub_imgs else ""
                        items.append({
                            "name": p.name,
                            "size_bytes": 0,
                            "size_formatted": f"Folder ({sub_count} panel)",
                            "is_folder": True,
                            "panel_count": sub_count,
                            "thumb_url": thumb,
                            "url": "",
                            "zip_url": f"/api/output/chapter/download-zip?name={urllib.parse.quote(p.name)}",
                            "mtime": p.stat().st_mtime,
                        })
            self._send_json(items)
        elif path.startswith("/view/input/"):
            rel_name = urllib.parse.unquote(path[len("/view/input/"):])
            self._serve_media(INPUT_DIR / rel_name, base_dir=INPUT_DIR)
        elif path.startswith("/view/output/"):
            rel_name = urllib.parse.unquote(path[len("/view/output/"):])
            self._serve_media(OUTPUT_DIR / rel_name, base_dir=OUTPUT_DIR)
        else:
            self._send_json({"error": "Endpoint GET tidak ditemukan", "path": path}, status=404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_len = int(self.headers.get("Content-Length", 0))
        body_bytes = self.rfile.read(content_len) if content_len > 0 else b"{}"

        try:
            req_data = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
        except Exception:
            req_data = {}

        if path == "/api/check-gemini-key":
            key = req_data.get("key", "")
            res = check_single_gemini_key(key, check_models=True)
            self._send_json(res)

        elif path == "/api/check-deepl":
            key = req_data.get("key", "")
            res = check_deepl_status(key)
            self._send_json(res)

        elif path == "/api/check-mymemory":
            res = check_mymemory_status()
            self._send_json(res)

        elif path == "/api/check-all":
            env = read_env_data()
            keys = env["gemini_keys"]
            gemini_results = []
            model_benchmark = {}
            deepl_res = {}
            mymemory_res = {}

            with ThreadPoolExecutor(max_workers=10) as executor:
                key_futures = {executor.submit(check_single_gemini_key, k, False): k for k in keys}
                model_future = executor.submit(check_single_gemini_key, keys[0], True) if keys else None
                deepl_future = executor.submit(check_deepl_status, env["deepl_api_key"])
                mymemory_future = executor.submit(check_mymemory_status)

                for f in as_completed(key_futures):
                    gemini_results.append(f.result())

                if model_future:
                    primary_test = model_future.result()
                    model_benchmark = primary_test.get("models", {})

                deepl_res = deepl_future.result()
                mymemory_res = mymemory_future.result()

            key_order = {k: i for i, k in enumerate(keys)}
            gemini_results.sort(key=lambda x: key_order.get(x["key"], 999))
            if gemini_results and model_benchmark:
                gemini_results[0]["models"] = model_benchmark

            self._send_json({
                "env": env,
                "candidate_models": CANDIDATE_MODELS,
                "gemini": gemini_results,
                "model_benchmark": model_benchmark,
                "deepl": deepl_res,
                "mymemory": mymemory_res,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            })

        elif path == "/api/translation/start":
            success = job_manager.start_job(req_data)
            self._send_json({
                "success": success,
                "message": "Proses translasi berhasil dimulai!" if success else "Proses lain sedang berjalan.",
            })

        elif path == "/api/translation/cancel":
            job_manager.cancel()
            self._send_json({"success": True, "message": "Perintah pembatalan dikirim."})

        elif path == "/api/upload":
            # Handles upload of image
            filename = req_data.get("filename", f"upload_{int(time.time())}.jpg")
            data_b64 = req_data.get("data", "")
            if not data_b64:
                self._send_json({"success": False, "error": "Data kosong"}, status=400)
                return

            if "," in data_b64:
                data_b64 = data_b64.split(",", 1)[1]

            try:
                dest = INPUT_DIR / filename
                dest.write_bytes(base64.b64decode(data_b64))
                self._send_json({
                    "success": True,
                    "filename": filename,
                    "size_formatted": _format_size(dest.stat().st_size),
                    "url": f"/view/input/{urllib.parse.quote(filename)}",
                })
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, status=500)

        elif path == "/api/open-folder":
            folder = req_data.get("folder", "output")
            target = OUTPUT_DIR if folder == "output" else INPUT_DIR
            try:
                if sys.platform == "win32":
                    os.startfile(str(target))
                else:
                    import subprocess
                    subprocess.Popen(["xdg-open", str(target)])
                self._send_json({"success": True, "message": f"Folder {target.name} dibuka."})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)})

        elif path == "/api/test-translation":
            text = req_data.get("text", "안녕 세상아")
            provider = req_data.get("provider", "gemini")
            model_name = req_data.get("model_name", "gemini-3-flash-preview")
            target_lang = req_data.get("target_lang", "Indonesian")
            res = perform_test_translation(text, provider, model_name, target_lang)
            self._send_json(res)

        elif path == "/api/save-env":
            success = write_env_data(req_data)
            self._send_json({"success": success, "message": "File .env berhasil diperbarui!"})

        elif path == "/api/auto-optimize":
            env = read_env_data()
            seen = set()
            clean_keys = []
            for k in env["gemini_keys"]:
                ck = k.strip()
                if ck and ck not in seen:
                    seen.add(ck)
                    clean_keys.append(ck)

            env["gemini_keys"] = clean_keys
            env["model_name"] = "gemini-3-flash-preview"
            env["translation_provider"] = "auto"
            write_env_data(env)

            self._send_json({
                "success": True,
                "message": "File .env berhasil dioptimasi!",
                "env": env,
            })
        elif path == "/api/output/download-custom-zip":
            chapter_name = req_data.get("chapter_name", "webtoon_sorted")
            panel_items = req_data.get("panels", [])
            clean_name = re.sub(r'[\\/*?:"<>|]', "_", chapter_name) or "webtoon_sorted"

            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for idx, p in enumerate(panel_items):
                    out_fname = f"panel_{idx+1:03d}.jpg"
                    if "data" in p and p["data"]:
                        b64 = p["data"]
                        if "," in b64:
                            b64 = b64.split(",", 1)[1]
                        try:
                            zf.writestr(out_fname, base64.b64decode(b64))
                        except Exception:
                            pass
                    elif "url" in p and p["url"]:
                        u = p["url"]
                        if u.startswith("/view/output/"):
                            rel = urllib.parse.unquote(u[len("/view/output/"):])
                            fpath = OUTPUT_DIR / rel
                            if fpath.exists() and fpath.is_file():
                                ext = fpath.suffix.lower() or ".jpg"
                                zf.write(fpath, arcname=f"panel_{idx+1:03d}{ext}")
                        elif u.startswith("/view/input/"):
                            rel = urllib.parse.unquote(u[len("/view/input/"):])
                            fpath = INPUT_DIR / rel
                            if fpath.exists() and fpath.is_file():
                                ext = fpath.suffix.lower() or ".jpg"
                                zf.write(fpath, arcname=f"panel_{idx+1:03d}{ext}")

            zip_bytes = zip_buffer.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{clean_name}_sorted.zip"')
            self.send_header("Content-Length", str(len(zip_bytes)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(zip_bytes)
            return

        elif path == "/api/save-custom-chapter":
            chapter_name = req_data.get("chapter_name", f"chapter_custom_{int(time.time())}")
            clean_name = re.sub(r'[\\/*?:"<>|]', "_", chapter_name) or "chapter_custom"
            panel_items = req_data.get("panels", [])

            dest_folder = OUTPUT_DIR / clean_name
            dest_folder.mkdir(parents=True, exist_ok=True)

            saved_count = 0
            for idx, p in enumerate(panel_items):
                out_name = f"panel_{idx+1:03d}.jpg"
                dest_file = dest_folder / out_name
                if "data" in p and p["data"]:
                    b64 = p["data"]
                    if "," in b64:
                        b64 = b64.split(",", 1)[1]
                    try:
                        dest_file.write_bytes(base64.b64decode(b64))
                        saved_count += 1
                    except Exception:
                        pass
                elif "url" in p and p["url"]:
                    u = p["url"]
                    src = None
                    if u.startswith("/view/output/"):
                        rel = urllib.parse.unquote(u[len("/view/output/"):])
                        src = OUTPUT_DIR / rel
                    elif u.startswith("/view/input/"):
                        rel = urllib.parse.unquote(u[len("/view/input/"):])
                        src = INPUT_DIR / rel
                    if src and src.exists() and src.is_file():
                        ext = src.suffix.lower() or ".jpg"
                        target = dest_folder / f"panel_{idx+1:03d}{ext}"
                        shutil.copy2(src, target)
                        saved_count += 1

            self._send_json({
                "success": True,
                "message": f"Berhasil menyimpan {saved_count} panel ke folder '{clean_name}'",
                "folder_name": clean_name,
                "saved_count": saved_count
            })

        else:
            self._send_json({"error": "Endpoint POST tidak ditemukan", "path": path}, status=404)


def start_gui_server(port: int = 5000, open_browser: bool = True):
    actual_port = port
    for p in range(port, port + 10):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", p), ApiHandler)
            actual_port = p
            break
        except OSError:
            continue
    else:
        server = ThreadingHTTPServer(("127.0.0.1", 0), ApiHandler)
        actual_port = server.server_address[1]

    url = f"http://127.0.0.1:{actual_port}"
    print(f"\n=======================================================")
    print(f"🚀 AUTO COMIC TRANSLATOR STUDIO BERJALAN DI:")
    print(f"   👉 {url}")
    print(f"=======================================================\n")

    if open_browser:
        from core.downloader import open_in_browser
        try:
            open_in_browser(url)
        except Exception:
            import webbrowser
            try:
                webbrowser.open(url)
            except Exception:
                pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nGUI Server dimatikan.")
        server.server_close()


if __name__ == "__main__":
    start_gui_server(port=5000, open_browser=True)
