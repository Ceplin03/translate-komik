import json
import base64
import io
import sys
import time
from typing import List, Literal, Optional
from PIL import Image
from pydantic import BaseModel, Field, model_validator
from config.settings import GEMINI_API_KEY, TARGET_LANGUAGE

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



class ComicTextBox(BaseModel):
    box_2d: List[int] = Field(
        default_factory=lambda: [0, 0, 1000, 1000],
        description="[ymin, xmin, ymax, xmax] normalized bounding box coordinates on a 0-1000 scale.",
    )
    source_text: str = Field(
        default="",
        description="Original Korean/source text extracted from inside the bubble/box.",
    )
    translated_text: str = Field(
        default="",
        description="Accurate, contextual, and natural Indonesian translation tailored for manhwa dialogue.",
    )
    bubble_type: Literal["dialogue", "narration", "thought", "sfx"] = Field(
        default="dialogue",
        description="Category of the text container: dialogue, narration, thought, or sfx.",
    )
    background_color: Literal["white", "black", "other"] = Field(
        default="white",
        description="Dominant interior color of the bubble.",
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data):
        if not isinstance(data, dict):
            return data
        # Handle field aliases from various model versions
        if "box_2d" not in data:
            if "box" in data:
                data["box_2d"] = data["box"]
            elif "bounding_box" in data:
                data["box_2d"] = data["bounding_box"]
            elif "coords" in data:
                data["box_2d"] = data["coords"]
            else:
                data["box_2d"] = [0, 0, 1000, 1000]

        if "source_text" not in data:
            if "text" in data:
                data["source_text"] = data["text"]
            elif "korean_text" in data:
                data["source_text"] = data["korean_text"]
            elif "original_text" in data:
                data["source_text"] = data["original_text"]
            elif "korean" in data:
                data["source_text"] = data["korean"]
            else:
                data["source_text"] = ""

        if "translated_text" not in data:
            if "translation" in data:
                data["translated_text"] = data["translation"]
            elif "indonesian_text" in data:
                data["translated_text"] = data["indonesian_text"]
            elif "target_text" in data:
                data["translated_text"] = data["target_text"]
            else:
                data["translated_text"] = data.get("source_text", "")

        return data


class ComicPageAnalysis(BaseModel):
    items: List[ComicTextBox] = Field(
        default_factory=list,
        description="List of detected text elements ordered chronologically from top to bottom.",
    )


class GeminiComicEngine:
    # High-performance multimodal model pool (active, verified models)
    MODEL_POOL = [
        "gemini-3-flash-preview",
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
        "gemini-3.7-flash",
    ]

    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        import os
        raw_keys = api_key or os.getenv("GEMINI_API_KEYS", "") or GEMINI_API_KEY
        self.api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
        if not self.api_keys:
            self.api_keys = [""]
        self.current_key_idx = 0
        self.current_model_idx = 0
        if model_name:
            if model_name in self.MODEL_POOL:
                self.current_model_idx = self.MODEL_POOL.index(model_name)
            else:
                # Add custom or newly released model to the front of pool
                self.MODEL_POOL.insert(0, model_name)
                self.current_model_idx = 0

    @property
    def api_key(self) -> str:
        return self.api_keys[self.current_key_idx]

    def rotate_to_next_key(self) -> bool:
        """Rotates to next available API key. Returns False if a full cycle across all keys completed."""
        if len(self.api_keys) > 1:
            prev_idx = self.current_key_idx
            self.current_key_idx = (self.current_key_idx + 1) % len(self.api_keys)
            _safe_print(f"    🔄 [Key-Rotation] Mengganti API Key (Key #{prev_idx + 1} -> Key #{self.current_key_idx + 1})...")
            # If we wrapped around to key 0, cycle is done
            if self.current_key_idx == 0:
                return False
            return True
        return False

    @property
    def current_model(self) -> str:
        return self.MODEL_POOL[self.current_model_idx]

    def rotate_to_next_model(self, reason: str = "limit"):
        prev_model = self.current_model
        self.current_model_idx = (self.current_model_idx + 1) % len(self.MODEL_POOL)
        new_model = self.current_model
        _safe_print(f"    🔄 [Auto-Switch] Model '{prev_model}' {reason}. Beralih ke '{new_model}'...")

    def analyze_and_translate(self, image: Image.Image) -> ComicPageAnalysis:
        """
        Sends an image slice to Gemini Multimodal Flash for OCR & Bounding Box extraction.
        Features Smart Multi-Model Failover & Exponential Backoff for 503/429 rate limits.
        """
        system_instruction = (
            f"You are a master Korean Manhwa / Webtoon localizer and typesetter translating into {TARGET_LANGUAGE}.\n"
            "Task:\n"
            "1. Detect all speech bubbles, thought clouds, narration boxes, and significant text in the comic image.\n"
            "2. Determine the exact bounding box for each bubble/text container using [ymin, xmin, ymax, xmax] coordinates normalized from 0 to 1000.\n"
            "3. Extract the exact Korean text inside the bubble.\n"
            f"4. Translate the dialogue into natural, engaging, and colloquial {TARGET_LANGUAGE} suited for webtoons "
            "(use natural casual pronouns like 'aku/kamu/kau/dia' or appropriate honorifics like 'Tuan/Nona/Kakak/Ketua' depending on context).\n"
            "5. Order the items logically in reading order (top to bottom).\n"
            "6. Identify the bubble type ('dialogue', 'narration', 'thought', or 'sfx') and interior color ('white', 'black', or 'other').\n"
            "Format strictly as JSON adhering to:\n"
            '{"items": [{"box_2d": [ymin, xmin, ymax, xmax], "source_text": "...", "translated_text": "...", "bubble_type": "dialogue", "background_color": "white"}]}'
        )

        # Convert PIL image to bytes
        img_byte_arr = io.BytesIO()
        image.save(img_byte_arr, format="JPEG", quality=90)
        img_bytes = img_byte_arr.getvalue()

        max_attempts = max(6, len(self.MODEL_POOL) * len(self.api_keys))
        last_error = None

        for attempt in range(max_attempts):
            model = self.current_model
            try:
                import httpx
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.api_key}"
                payload = {
                    "contents": [
                        {
                            "parts": [
                                {
                                    "inline_data": {
                                        "mime_type": "image/jpeg",
                                        "data": base64.b64encode(img_bytes).decode("utf-8"),
                                    }
                                },
                                {
                                    "text": "Extract and translate all speech bubbles and text containers in this comic strip. Return JSON adhering to schema."
                                },
                            ]
                        }
                    ],
                    "systemInstruction": {"parts": [{"text": system_instruction}]},
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.2,
                    },
                }

                res = httpx.post(url, json=payload, timeout=35.0)

                if res.status_code == 429:
                    err_json = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
                    err_msg = err_json.get("error", {}).get("message", "429 Rate Limit")
                    last_error = f"429: {err_msg}"
                    # Try next key first; if all keys cycled, switch model
                    if not self.rotate_to_next_key():
                        self.rotate_to_next_model(reason="kuota model tercapai (429)")
                    wait_sec = min(2.0 * ((attempt % 3) + 1), 6.0)
                    _safe_print(f"    ⏳ Jeda {wait_sec:.1f}s pendinginan kuota API...")
                    time.sleep(wait_sec)
                    continue

                if res.status_code == 404:
                    last_error = f"404 Model {model} tidak tersedia"
                    self.rotate_to_next_model(reason="model tidak tersedia (404)")
                    continue

                if res.status_code == 503:
                    last_error = f"503 Model {model} sedang padat"
                    self.rotate_to_next_model(reason="sedang padat/busy (503)")
                    time.sleep(2.0)
                    continue

                res.raise_for_status()
                res_json = res.json()
                raw_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
                # Clean any markdown fences if present
                clean_json_str = raw_text.strip()
                if clean_json_str.startswith("```json"):
                    clean_json_str = clean_json_str[7:]
                if clean_json_str.startswith("```"):
                    clean_json_str = clean_json_str[3:]
                if clean_json_str.endswith("```"):
                    clean_json_str = clean_json_str[:-3]
                clean_json_str = clean_json_str.strip()

                data = json.loads(clean_json_str)
                if isinstance(data, list):
                    analysis = ComicPageAnalysis(items=data)
                elif isinstance(data, dict) and "items" in data:
                    analysis = ComicPageAnalysis(**data)
                elif isinstance(data, dict):
                    analysis = ComicPageAnalysis(items=[data])
                else:
                    analysis = ComicPageAnalysis()

                # Apply Translation Provider or Automatic Rollback Chain
                from config.settings import TRANSLATION_PROVIDER, DEEPL_API_KEY
                if analysis and analysis.items:
                    for item in analysis.items:
                        if not item.source_text:
                            continue

                        mode = TRANSLATION_PROVIDER.lower()
                        needs_fallback = (not item.translated_text or item.translated_text.strip() == item.source_text.strip())

                        if mode == "deepl":
                            ext_trans = self._translate_external(item.source_text, provider="deepl", deepl_key=DEEPL_API_KEY)
                            if ext_trans:
                                item.translated_text = ext_trans
                        elif mode == "mymemory":
                            ext_trans = self._translate_external(item.source_text, provider="mymemory", deepl_key=DEEPL_API_KEY)
                            if ext_trans:
                                item.translated_text = ext_trans
                        elif mode in ["auto", "fallback"] or needs_fallback:
                            # Auto Rollback Chain: Gemini -> DeepL -> MyMemory
                            if needs_fallback:
                                _safe_print(f"    🔄 [Auto-Rollback] Menerjemahkan teks via provider cadangan...")
                                ext_trans = self._translate_external(item.source_text, provider="auto", deepl_key=DEEPL_API_KEY)
                                if ext_trans:
                                    item.translated_text = ext_trans

                return analysis

            except Exception as e:
                last_error = e
                err_msg = str(e)
                if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                    self.rotate_to_next_model(reason="mencapai batas kuota (429)")
                    wait_sec = min(3.0 * (attempt + 1), 12.0)
                    _safe_print(f"    ⏳ Jeda {wait_sec:.1f}s untuk pendinginan kuota API...")
                    time.sleep(wait_sec)
                elif "503" in err_msg or "UNAVAILABLE" in err_msg:
                    self.rotate_to_next_model(reason="sedang padat/busy (503)")
                    wait_sec = min(3.0 * (attempt + 1), 10.0)
                    _safe_print(f"    ⏳ Server Gemini sibuk (503), menunggu {wait_sec:.1f}s sebelum mencoba lagi...")
                    time.sleep(wait_sec)
                else:
                    _safe_print(f"    ⚠️ Warning ({err_msg[:60]}), mencoba ulang ({attempt+1}/{max_attempts})...")
                    time.sleep(2.0)

        raise RuntimeError(f"Semua percobaan gagal. Terakhir error: {last_error}")

    def _translate_external(self, text: str, provider: str, deepl_key: str) -> str:
        if not text or not text.strip():
            return text
        target_code = "ID"
        if "english" in TARGET_LANGUAGE.lower():
            target_code = "EN"

        # 1. Try DeepL API if key is present
        if deepl_key and deepl_key.strip():
            endpoint = "https://api-free.deepl.com/v2/translate" if deepl_key.strip().endswith(":fx") else "https://api.deepl.com/v2/translate"
            try:
                import httpx
                r = httpx.post(
                    endpoint,
                    headers={"Authorization": f"DeepL-Auth-Key {deepl_key.strip()}"},
                    data={"text": text, "target_lang": target_code},
                    timeout=10.0,
                )
                if r.status_code == 200:
                    trans = r.json()["translations"][0]["text"]
                    _safe_print(f"    ✨ [DeepL API] Translation success.")
                    return trans
            except Exception as e:
                _safe_print(f"    ⚠️ DeepL API warning ({e}), beralih ke provider cadangan berikutnya...")

        # 2. Try MyMemory Free API
        try:
            import httpx
            from urllib.parse import quote
            url = f"https://api.mymemory.translated.net/get?q={quote(text)}&langpair=ko|{target_code.lower()}"
            r = httpx.get(url, timeout=10.0)
            if r.status_code == 200:
                data = r.json()
                translated = data.get("responseData", {}).get("translatedText", "")
                if translated and not translated.startswith("MYMEMORY WARNING"):
                    _safe_print(f"    🌐 [MyMemory Free] Translation success.")
                    return translated
        except Exception as e:
            _safe_print(f"    ⚠️ MyMemory API warning ({e}).")

        return text
