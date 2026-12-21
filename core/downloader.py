import os
import sys
import re
import json
import time
import socket
import asyncio
import subprocess
from pathlib import Path
from urllib.parse import urlparse, urljoin
from typing import List, Dict, Tuple, Optional, Callable, Any
from bs4 import BeautifulSoup
from tqdm import tqdm
from curl_cffi import requests, CurlOpt
import httpx
import websockets
from config.settings import INPUT_DIR, TEMP_DIR

_DOH_CACHE: Dict[str, str] = {}


def _get_resolve_opts(url: str) -> Dict[Any, Any]:
    host = urlparse(url).netloc
    if not host:
        return {}
    if host not in _DOH_CACHE:
        try:
            r = httpx.get(
                f"https://1.1.1.1/dns-query?name={host}&type=A",
                headers={"accept": "application/dns-json"},
                timeout=3.5,
            )
            if r.status_code == 200:
                for a in r.json().get("Answer", []):
                    if a.get("type") == 1:
                        _DOH_CACHE[host] = a.get("data")
                        break
        except Exception:
            pass
    ip = _DOH_CACHE.get(host)
    if ip:
        port = 443 if url.startswith("https") else 80
        return {CurlOpt.RESOLVE: [f"{host}:{port}:{ip}"]}
    return {}

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _safe_print(text: str):
    try:
        print(text)
    except Exception:
        clean_text = text.encode("ascii", errors="ignore").decode("ascii")
        print(clean_text)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,ko;q=0.8,id;q=0.7",
}


def is_cloudflare_challenge(status_code: int, text: str) -> bool:
    if status_code in (403, 503):
        return True
    low = text.lower()
    markers = [
        "<title>just a moment...</title>",
        "challenges.cloudflare.com",
        "cf-turnstile",
        "cf-browser-verification",
        "enable javascript and cookies to continue",
        "_cf_chl_opt",
    ]
    return any(m in low for m in markers)


def find_system_browser() -> Optional[str]:
    """Locates the preferred Chromium-based browser (Brave first, then Chrome, then Edge)."""
    candidates = [
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def open_in_browser(url: str) -> bool:
    """
    Opens the given URL in the preferred browser (Brave prioritized).
    Falls back to the OS default browser if no known Chromium browser is found.
    Returns True if a browser was launched.
    """
    browser_exe = find_system_browser()
    try:
        if browser_exe:
            subprocess.Popen([browser_exe, url])
            return True
    except Exception:
        pass

    import webbrowser
    try:
        return webbrowser.open(url)
    except Exception:
        return False


def get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _cdp_get_page_data(ws_url: str) -> Tuple[str, str, Dict[str, str]]:
    async with websockets.connect(ws_url, max_size=50_000_000) as ws:
        await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {"expression": "document.title"}}))
        title_res = json.loads(await ws.recv())
        title = title_res.get("result", {}).get("result", {}).get("value", "") or ""

        await ws.send(json.dumps({"id": 2, "method": "Runtime.evaluate", "params": {"expression": "document.documentElement.outerHTML"}}))
        html_res = json.loads(await ws.recv())
        html = html_res.get("result", {}).get("result", {}).get("value", "") or ""

        await ws.send(json.dumps({"id": 3, "method": "Network.getCookies", "params": {}}))
        cookies_res = json.loads(await ws.recv())
        cookies_list = cookies_res.get("result", {}).get("cookies", [])
        cookies_dict = {c["name"]: c["value"] for c in cookies_list if "name" in c and "value" in c}

        return title, html, cookies_dict


def solve_cloudflare_manually(url: str, timeout: int = 120, status_cb: Optional[Callable[[str, str], None]] = None) -> Tuple[str, Dict[str, str]]:
    browser_exe = find_system_browser()
    if not browser_exe:
        raise RuntimeError("Google Chrome atau Microsoft Edge tidak ditemukan di sistem Windows.")

    port = get_free_port()
    profile_dir = TEMP_DIR / "cf_manual_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)

    msg = "Membuka browser... Silakan centang kotak Cloudflare (Verify you are human)."
    _safe_print(f"\n🌐 {msg}")
    if status_cb:
        status_cb("cloudflare_manual", msg)

    proc = subprocess.Popen([
        browser_exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir.resolve()}",
        "--no-first-run",
        "--no-default-browser-check",
        url,
    ])

    start_time = time.time()
    try:
        while time.time() - start_time < timeout:
            if proc.poll() is not None:
                raise RuntimeError("Jendela browser ditutup sebelum verifikasi selesai.")

            time.sleep(1.5)
            try:
                targets_res = httpx.get(f"http://127.0.0.1:{port}/json", timeout=2.0)
                if targets_res.status_code != 200:
                    continue
                targets = targets_res.json()
            except Exception:
                continue

            target_page = None
            for t in targets:
                t_url = t.get("url", "")
                if t.get("type") == "page" and not t_url.startswith("chrome://") and not t_url.startswith("edge://"):
                    target_page = t
                    break

            if not target_page:
                continue

            ws_url = target_page.get("webSocketDebuggerUrl")
            if not ws_url:
                continue

            try:
                title, html, cookies = asyncio.run(_cdp_get_page_data(ws_url))
            except Exception:
                continue

            cf_blocked = is_cloudflare_challenge(200, html) or "just a moment" in title.lower()
            has_clearance = "cf_clearance" in cookies

            if not cf_blocked or has_clearance:
                has_reader_dom = any(k in html for k in ["read-content", "reading-content", "page-break", "readerarea", "chapter-content"])
                if not has_reader_dom and (time.time() - start_time < 15):
                    time.sleep(1.0)
                    continue

                success_msg = "Verifikasi Cloudflare / Halaman berhasil dimuat!"
                _safe_print(f"✅ {success_msg}")
                if status_cb:
                    status_cb("cloudflare_success", success_msg)
                time.sleep(1.0)
                try:
                    title, html, cookies = asyncio.run(_cdp_get_page_data(ws_url))
                except Exception:
                    pass
                return html, cookies

        raise TimeoutError("Batas waktu verifikasi manual Cloudflare habis (120 detik).")
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


class ComicDownloader:
    @staticmethod
    def is_url(text: str) -> bool:
        text = text.strip()
        return text.startswith("http://") or text.startswith("https://")

    @classmethod
    def fetch_from_url(
        cls,
        url: str,
        on_cf_detected: Optional[Callable[[str], bool]] = None,
        status_callback: Optional[Callable[[str, str], None]] = None,
    ) -> List[Path]:
        url = url.strip()
        _safe_print(f"\n🌐 Menghubungi URL: {url} ...")

        parsed_u = urlparse(url)
        base_referer = f"{parsed_u.scheme}://{parsed_u.netloc}/"
        headers = dict(HEADERS)
        headers["Referer"] = base_referer

        resp = None
        html_content = ""
        cookies: Dict[str, str] = {}

        try:
            resp = requests.get(
                url,
                headers=headers,
                impersonate="chrome124",
                verify=False,
                curl_options=_get_resolve_opts(url),
                timeout=30.0,
                allow_redirects=True,
            )
            status_code = resp.status_code
        except Exception as e:
            status_code = 503
            html_content = str(e)

        content_type = resp.headers.get("content-type", "").lower() if resp else ""

        if resp and ("image" in content_type or any(url.lower().endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".webp"])):
            filename = Path(urlparse(url).path).name or "webtoon_image.jpg"
            if not any(filename.lower().endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".webp"]):
                filename += ".jpg"

            dest_path = INPUT_DIR / filename
            with open(dest_path, "wb") as f:
                f.write(resp.content)
            _safe_print(f"📥 Gambar berhasil diunduh ke: {dest_path}")
            return [dest_path]

        try:
            html_content = resp.text if resp else ""
        except Exception:
            html_content = ""

        if is_cloudflare_challenge(status_code, html_content):
            _safe_print("⚠️ Terdeteksi proteksi Cloudflare pada link tersebut.")
            allow_manual = True
            if on_cf_detected:
                allow_manual = on_cf_detected(url)

            if allow_manual:
                html_content, cookies = solve_cloudflare_manually(url, status_cb=status_callback)
                if cookies:
                    session.cookies.update(cookies)
            else:
                raise RuntimeError("Proses dibatalkan karena halaman terproteksi Cloudflare.")

        _safe_print("📑 Mengekstrak gambar panel dari halaman komik...")
        soup = BeautifulSoup(html_content, "html.parser")

        title = soup.title.string.strip() if soup.title and soup.title.string else "webtoon_chapter"
        slug = re.sub(r'[\\/*?:"<>|]', "", title)[:40].strip() or "webtoon_chapter"
        chapter_dir = INPUT_DIR / slug
        chapter_dir.mkdir(parents=True, exist_ok=True)

        reader_selectors = [
            ".read-content .page-break img",
            ".reading-content .page-break img",
            ".read-content img",
            ".reading-content img",
            "#readerarea img",
            ".reader-area img",
            ".chapter-content img",
            ".entry-content img",
        ]
        img_tags = []
        is_targeted_reader = False
        for sel in reader_selectors:
            found = soup.select(sel)
            if found:
                img_tags = found
                is_targeted_reader = True
                break

        if not img_tags:
            img_tags = soup.find_all("img")

        img_urls = []

        for img in img_tags:
            src = (
                img.get("data-src")
                or img.get("data-lazy-src")
                or img.get("data-original")
                or img.get("data-url")
                or img.get("data-echo")
                or img.get("data-full-url")
                or img.get("src")
            )
            if not src:
                continue

            src = src.strip()
            if (
                src.startswith("data:image")
                or src.endswith(".svg")
                or src.endswith(".gif")
            ):
                continue

            if not is_targeted_reader and (
                "logo" in src.lower()
                or "avatar" in src.lower()
                or "banner" in src.lower()
                or "icon" in src.lower()
            ):
                continue

            abs_url = urljoin(url, src)
            if abs_url not in img_urls:
                img_urls.append(abs_url)

        if not img_urls:
            for script in soup.find_all("script"):
                stext = script.string or ""
                if any(kw in stext.lower() for kw in ["queries", "images", "chapter", "pages", "reader"]):
                    matches = re.findall(r'https?://[^\s"\'\\]+\.(?:jpg|jpeg|png|webp)', stext, re.IGNORECASE)
                    for m in matches:
                        if not any(x in m.lower() for x in ["logo", "avatar", "icon", "banner", "@280", "cover"]):
                            abs_m = urljoin(url, m)
                            if abs_m not in img_urls:
                                img_urls.append(abs_m)

        if not img_urls:
            raise ValueError("Tidak dapat menemukan gambar panel pada halaman web ini.")

        _safe_print(f"🖼️ Ditemukan {len(img_urls)} gambar panel. Mengunduh...")
        if status_callback:
            status_callback("downloading_panels", f"Ditemukan {len(img_urls)} gambar panel. Mengunduh...")

        downloaded_files = []

        for idx, img_url in enumerate(tqdm(img_urls, desc="Download Panel")):
            try:
                img_resp = requests.get(
                    img_url,
                    headers=headers,
                    cookies=cookies,
                    impersonate="chrome124",
                    verify=False,
                    curl_options=_get_resolve_opts(img_url),
                    timeout=25.0,
                    allow_redirects=True,
                )
                if img_resp.status_code == 200:
                    ext = ".jpg"
                    if ".png" in img_url.lower():
                        ext = ".png"
                    elif ".webp" in img_url.lower():
                        ext = ".webp"

                    dest_file = chapter_dir / f"panel_{idx+1:03d}{ext}"
                    with open(dest_file, "wb") as f:
                        f.write(img_resp.content)
                    downloaded_files.append(dest_file)
            except Exception as e:
                _safe_print(f"  ⚠️ Gagal unduh {img_url}: {e}")

        _safe_print(f"✅ Selesai mengunduh {len(downloaded_files)} panel ke: {chapter_dir}")
        return downloaded_files
