import asyncio
import concurrent.futures
import csv
import difflib
import hashlib
import hmac
import html
import io
import os
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path

import requests
import streamlit as st
import streamlit.components.v1 as components

# ---------------------------------------------------------------------------
# 1. KONFIGURASI HALAMAN & TEMA (Selaras dengan خَرِيطَةُ الْإِمْلَاءِ)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="خَرِيطَةُ الْإِمْلَاءِ — الإملاء الاستماعي (الباب ٣)",
    page_icon="🎧",
    layout="centered",
    initial_sidebar_state="collapsed",
)

PRIMARY = "#2bb5a0"
PRIMARY_DARK = "#1f8f7e"
PRIMARY_SOFT = "#eaf8f6"
BORDER_SOFT = "#b8e6de"
TTS_CACHE_DIR = Path("/tmp/kharitah_imla_tts")

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Noto+Naskh+Arabic:wght@400;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Plus Jakarta Sans', sans-serif;
    }}
    .hero-card {{
        background: linear-gradient(135deg, {PRIMARY} 0%, {PRIMARY_DARK} 100%);
        color: #ffffff;
        padding: 1.4rem 1.6rem;
        border-radius: 16px;
        text-align: center;
        margin-bottom: 1.2rem;
        box-shadow: 0 6px 18px rgba(43, 181, 160, 0.22);
    }}
    .hero-title-ar {{
        font-family: 'Amiri', 'Traditional Arabic', 'Noto Naskh Arabic', serif;
        font-size: 2.3rem;
        font-weight: 700;
        direction: rtl;
        margin: 0;
        line-height: 1.35;
    }}
    .hero-sub-ar {{
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', serif;
        font-size: 1.15rem;
        direction: rtl;
        opacity: 0.96;
        margin: 0.2rem 0 0.35rem 0;
    }}
    .hero-sub-id {{
        font-size: 0.9rem;
        opacity: 0.9;
        margin: 0;
    }}
    .rtl-box {{
        direction: rtl;
        text-align: right;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', 'Amiri', serif;
        font-size: 1.15rem;
        line-height: 1.8;
    }}
    .rule-badge {{
        display: inline-block;
        background: #dff4f0;
        color: #165e53;
        border: 1px solid #a7dfd4;
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 0.85rem;
        font-weight: 600;
        margin-bottom: 0.35rem;
    }}
    .info-card {{
        background-color: {PRIMARY_SOFT};
        border: 1px solid {BORDER_SOFT};
        border-right: 5px solid {PRIMARY};
        border-radius: 12px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 1rem;
    }}
    .audio-card {{
        background-color: #ffffff;
        border: 1.5px solid {BORDER_SOFT};
        border-radius: 14px;
        padding: 1rem 1.15rem;
        margin-bottom: 0.95rem;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
    }}
    .item-label-ar {{
        direction: rtl;
        text-align: right;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', serif;
        font-size: 1.05rem;
        font-weight: 600;
        color: {PRIMARY_DARK};
        margin: 0.55rem 0 0.15rem 0;
    }}
    input[type="text"], textarea {{
        direction: rtl !important;
        text-align: right !important;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', 'Amiri', serif !important;
        font-size: 1.22rem !important;
    }}
    div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button {{
        background-color: {PRIMARY};
        color: #ffffff;
        border: none;
        border-radius: 10px;
        font-weight: 600;
        padding: 0.5rem 1.1rem;
    }}
    div.stButton > button:hover, div.stFormSubmitButton > button:hover, div.stDownloadButton > button:hover {{
        background-color: {PRIMARY_DARK};
        color: #ffffff;
    }}
    .eval-item {{
        border: 1px solid #e5ecea;
        border-radius: 10px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.65rem;
        background: #ffffff;
    }}
    .eval-ok {{
        border-right: 5px solid #2bb5a0;
        background: #f3fbf9;
    }}
    .eval-err {{
        border-right: 5px solid #d9534f;
        background: #fff7f7;
    }}
    .w-ok {{
        background: #d8f3ee;
        color: #0e5a4e;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        display: inline-block;
    }}
    .w-err {{
        background: #ffd9d8;
        color: #8b1e1b;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        text-decoration: underline wavy #d9534f;
        display: inline-block;
    }}
    .w-miss {{
        background: #f2f2f2;
        color: #666;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        font-style: italic;
        display: inline-block;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 2. UTILITAS SECRETS, PARAMETER URL & BANK SOAL (BAB 3: الْحَذْفُ وَالزِّيَادَةُ)
# ---------------------------------------------------------------------------
def get_secret(key: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(key, default)).strip()
    except Exception:
        return default


def get_param(key: str, default: str = "") -> str:
    try:
        val = st.query_params.get(key, default)
        if isinstance(val, list):
            return str(val[0]) if val else default
        return str(val)
    except Exception:
        return default


def verify_admin_password(entered_pw: str) -> bool:
    expected_pw = get_secret("ADMIN_PASSWORD")
    if not entered_pw or not expected_pw:
        return False
    return hmac.compare_digest(entered_pw.encode("utf-8"), expected_pw.encode("utf-8"))


VOICE_OPTIONS = {
    "Hamed — Pria (Saudi, Fuṣḥā)": "ar-SA-HamedNeural",
    "Zariyah — Wanita (Saudi, Fuṣḥā)": "ar-SA-ZariyahNeural",
    "Shakir — Pria (Mesir, Fuṣḥā)": "ar-EG-ShakirNeural",
    "Salma — Wanita (Mesir, Fuṣḥā)": "ar-EG-SalmaNeural",
}

ARABIC_ORD = [
    "الْأُولَى",
    "الثَّانِيَةُ",
    "الثَّالِثَةُ",
    "الرَّابِعَةُ",
    "الْخَامِسَةُ",
    "السَّادِسَةُ",
    "السَّابِعَةُ",
    "الثَّامِنَةُ",
    "التَّاسِعَةُ",
    "الْعَاشِرَةُ",
]

DATA_SOAL = {
    "3": {
        "judul_ar": "الْفَصْلُ الثَّالِثُ: الْحَذْفُ وَالزِّيَادَةُ",
        "judul_id": "Bab 3: Al-Hadzf wa Az-Ziyadah (Penghapusan & Penambahan Huruf)",
        "levels": {
            "1": {
                "label": "المستوى ١: مفردات وتراكيب (١٠ كلمات)",
                "tab_title": "المستوى 1 (10 Kata/Frasa)",
                "tipe": "kata",
                "ord_prefix_ar": "الْكَلِمَةُ",
                "default_repeat": 3,
                "default_rep_pause": 2,
                "default_write_pause": 13,
                "muqaddimah_ar": (
                    "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
                    "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
                    "أَهْلًا بِكُمْ فِي تَدْرِيبِ الْإِمْلَاءِ الِاسْتِمَاعِيِّ، فِي بَابِ الْحَذْفِ وَالزِّيَادَةِ، لِلْمُسْتَوَى الْأَوَّلِ. "
                    "سَأَقْرَأُ كُلَّ كَلِمَةٍ أَوْ تَرْكِيبٍ ثَلَاثَ مَرَّاتٍ. اِسْتَمِعُوا جَيِّدًا، ثُمَّ اكْتُبُوا مَا تَسْمَعُونَهُ. "
                    "هَلْ أَنْتُمْ مُسْتَعِدُّونَ؟ لِنَبْدَأْ!"
                ),
                "penutup_ar": (
                    "اِنْتَهَى تَدْرِيبُ الْإِمْلَاءِ. رَاجِعُوا كِتَابَتَكُمْ مَرَّةً أُخْرَى. "
                    "بَارَكَ اللَّهُ فِيكُمْ، وَالسَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ."
                ),
                "instruksi_ar": "أَوْقِفُوا التَّصْحِيحَ التِّلْقَائِيَّ ← اِسْتَمِعُوا لِلصَّوْتِ (٣ مَرَّاتٍ لِكُلِّ رَقْمٍ) ← اُكْتُبُوا ١٠ كَلِمَاتٍ أَوْ تَرَاكِيبَ ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
                "instruksi_id": "Klik Buat & Muat Audio Dikte (dibaca 3 kali dengan jeda tulis 13 detik), atau gunakan Putar Ulang Per Nomor.",
                "audio_secret_key": "AUDIO_BAB3_L1_URL",
                "local_audio_candidates": ["audio/bab3_istimai_l1.mp3", "audio/bab3_istimai_l1.wav"],
                "items": [
                    {"text": "هٰذَا", "rule": "حذف الألف (اسم إشارة)"},
                    {"text": "لٰكِنَّ", "rule": "حذف الألف (لكنّ)"},
                    {"text": "أُولُو الْعِلْمِ", "rule": "زيادة الواو + حذف النون للإضافة"},
                    {"text": "أُولَاتُ الْأَلْبَابِ", "rule": "زيادة الواو"},
                    {"text": "عَمْرُو بْنُ الْعَاصِ", "rule": "واو فارقة + حذف همزة ابن"},
                    {"text": "عَمْرًا", "rule": "سقوط واو عمرو في النصب"},
                    {"text": "مُهَنْدِسُو الشَّرِكَةِ", "rule": "حذف النون للإضافة"},
                    {"text": "مِائَةُ طَالِبٍ", "rule": "زيادة الألف"},
                    {"text": "لَمْ يَدْعُ", "rule": "حذف حرف العلة للجزم"},
                    {"text": "يَدْعُو", "rule": "واو أصلية"},
                ],
            },
            "2": {
                "label": "المستوى ٢: جمل كاملة (٤ جمل)",
                "tab_title": "المستوى 2 (4 Kalimat)",
                "tipe": "kalimat",
                "ord_prefix_ar": "الْجُمْلَةُ",
                "default_repeat": 2,
                "default_rep_pause": 3,
                "default_write_pause": 14,
                "muqaddimah_ar": (
                    "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
                    "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
                    "أَهْلًا بِكُمْ فِي تَدْرِيبِ الْإِمْلَاءِ الِاسْتِمَاعِيِّ، فِي بَابِ الْحَذْفِ وَالزِّيَادَةِ، لِلْمُسْتَوَى الثَّانِي. "
                    "سَأَقْرَأُ كُلَّ جُمْلَةٍ مَرَّتَيْنِ. اِسْتَمِعُوا جَيِّدًا، ثُمَّ اكْتُبُوا الْجُمْلَةَ كَامِلَةً. "
                    "هَلْ أَنْتُمْ مُسْتَعِدُّونَ؟ لِنَبْدَأْ!"
                ),
                "penutup_ar": (
                    "اِنْتَهَى تَدْرِيبُ الْإِمْلَاءِ. رَاجِعُوا كِتَابَتَكُمْ مَرَّةً أُخْرَى. "
                    "بَارَكَ اللَّهُ فِيكُمْ، وَالسَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ."
                ),
                "instruksi_ar": "أَوْقِفُوا التَّصْحِيحَ التِّلْقَائِيَّ ← اِسْتَمِعُوا لِلصَّوْتِ ← اُكْتُبُوا ٤ جُمَلٍ كَامِلَةٍ ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
                "instruksi_id": "Klik Buat & Muat Audio Dikte untuk 4 kalimat (dibaca 2 kali per kalimat).",
                "audio_secret_key": "AUDIO_BAB3_L2_URL",
                "local_audio_candidates": ["audio/bab3_istimai_l2.mp3", "audio/bab3_istimai_l2.wav"],
                "items": [
                    {"text": "هٰذَا كِتَابُ النَّحْوِ، وَذٰلِكَ مَرْجِعُ الْإِمْلَاءِ.", "rule": "حذف الألف في أسماء الإشارة"},
                    {"text": "حَضَرَ مُعَلِّمُو الْمَدْرَسَةِ ثُمَّ خَرَجُوا بَعْدَ الِاجْتِمَاعِ.", "rule": "حذف النون + ألف فارقة"},
                    {"text": "رَأَيْتُ عَمْرًا، لٰكِنَّ أَخَاهُ لَمْ يَأْتِ.", "rule": "سقوط واو عمرو + حذف الألف"},
                    {"text": "لَا تَنْسَ مَا تَعَلَّمْتَ، فَالْعِلْمُ نُورٌ.", "rule": "حذف حرف العلة"},
                ],
            },
            "3": {
                "label": "المستوى ٣: نصوص أكاديمية (فقرتان)",
                "tab_title": "المستوى 3 (2 Paragraf)",
                "tipe": "paragraf",
                "ord_prefix_ar": "الْفِقْرَةُ",
                "default_repeat": 1,
                "default_rep_pause": 2,
                "default_write_pause": 15,
                "muqaddimah_ar": (
                    "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
                    "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
                    "أَهْلًا بِكُمْ فِي تَدْرِيبِ الْإِمْلَاءِ الِاسْتِمَاعِيِّ، فِي بَابِ الْحَذْفِ وَالزِّيَادَةِ، لِلْمُسْتَوَى الثَّالِثِ. "
                    "سَأَقْرَأُ فِقْرَتَيْنِ بِتَمَهُّلٍ. اِسْتَمِعُوا جَيِّدًا، ثُمَّ اكْتُبُوا كُلَّ فِقْرَةٍ فِي خَانَتِهَا. "
                    "هَلْ أَنْتُمْ مُسْتَعِدُّونَ؟ لِنَبْدَأْ!"
                ),
                "penutup_ar": (
                    "اِنْتَهَى تَدْرِيبُ الْإِمْلَاءِ. رَاجِعُوا كِتَابَتَكُمْ مَرَّةً أُخْرَى. "
                    "بَارَكَ اللَّهُ فِيكُمْ، وَالسَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ."
                ),
                "instruksi_ar": "أَوْقِفُوا التَّصْحِيحَ التِّلْقَائِيَّ ← اِسْتَمِعُوا لِلنَّصِّ ← اُكْتُبُوا كُلَّ فِقْرَةٍ فِي خَانَتِهَا ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
                "instruksi_id": "Klik Buat & Muat Audio Dikte untuk 2 paragraf teks akademik.",
                "audio_secret_key": "AUDIO_BAB3_L3_URL",
                "local_audio_candidates": ["audio/bab3_istimai_l3.mp3", "audio/bab3_istimai_l3.wav"],
                "items": [
                    {
                        "text": "تُعَدُّ مَسَائِلُ الْحَذْفِ وَالزِّيَادَةِ مِنْ أَدَقِّ مَبَاحِثِ الرَّسْمِ الْإِمْلَائِيِّ؛ إِذْ يَظْهَرُ الْفَرْقُ بَيْنَ «عَمْرُو بْنِ الْعَاصِ» وَ«عُمَرَ» عِنْدَ غِيَابِ الشَّكْلِ، كَمَا يَتَأَكَّدُ حَذْفُ النُّونِ فِي «أُولُو الْعِلْمِ» وَ«مُعَلِّمُو الْبَحْثِ» عِنْدَ الْإِضَافَةِ.",
                        "rule": "التمييز الإملائي والدلالي للحذف والزيادة",
                    },
                    {
                        "text": "وَيَلْزَمُ الْكَاتِبَ التَّفْرِيقُ بَيْنَ وَاوِ الْجَمَاعَةِ الْمَقْرُونَةِ بِالْأَلِفِ الْفَارِقَةِ فِي «كِتَابَةٍ فِعْلِيَّةٍ كَتَبُوا» وَبَيْنَ الْوَاوِ الْأَصْلِيَّةِ الَّتِي تَسْقُطُ جَازِمَةً فِي مِثْلِ «لَمْ يَدْعُ».",
                        "rule": "واو الجماعة والألف الفارقة مقابل الواو الأصلية",
                    },
                ],
            },
        },
    }
}


# ---------------------------------------------------------------------------
# 3. MESIN AUDIO: FILE LOKAL / GOOGLE DRIVE / GENERATOR TTS OTOMATIS
# ---------------------------------------------------------------------------
def safe_play_audio(audio_data, fmt: str = "audio/mp3", autoplay: bool = False):
    if autoplay:
        try:
            st.audio(audio_data, format=fmt, autoplay=True)
            return
        except TypeError:
            pass
    st.audio(audio_data, format=fmt)


def extract_gdrive_id(url: str) -> str | None:
    if not url:
        return None
    for pat in (r"/file/d/([a-zA-Z0-9_-]+)", r"[?&]id=([a-zA-Z0-9_-]+)"):
        match = re.search(pat, url)
        if match:
            return match.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]{20,}", url.strip()):
        return url.strip()
    return None


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_gdrive_audio(drive_id: str) -> tuple[bytes | None, str]:
    dl_urls = [
        f"https://drive.usercontent.google.com/download?id={drive_id}&export=download&confirm=t",
        f"https://drive.google.com/uc?export=download&id={drive_id}",
    ]
    headers = {"User-Agent": "Mozilla/5.0"}
    for u in dl_urls:
        try:
            r = requests.get(u, headers=headers, timeout=(10, 30), allow_redirects=True)
            if r.status_code != 200 or not r.content:
                continue
            ctype = r.headers.get("Content-Type", "").lower()
            head = r.content[:200].lower()
            if b"<html" in head or b"<!doctype html" in head:
                continue
            if "audio/wav" in ctype or r.content.startswith(b"RIFF"):
                return r.content, "audio/wav"
            if "audio/mpeg" in ctype or r.content.startswith(b"ID3") or r.content[:2] in (b"\xff\xfb", b"\xff\xf3"):
                return r.content, "audio/mp3"
            if "audio" in ctype or "octet-stream" in ctype:
                return r.content, "audio/mp3"
        except Exception:
            continue
    return None, ""


def _run_async(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


async def _edge_tts_bytes(text: str, voice: str, rate_str: str, timeout_s: float = 10.0) -> bytes:
    import edge_tts

    async def _collect() -> bytes:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate_str)
        buf = io.BytesIO()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                buf.write(chunk["data"])
        return buf.getvalue()

    data = await asyncio.wait_for(_collect(), timeout=timeout_s)
    if not data:
        raise RuntimeError("edge-tts mengembalikan audio kosong.")
    return data


def _gtts_bytes(text: str, slow: bool = False) -> bytes:
    from gtts import gTTS

    buf = io.BytesIO()
    gTTS(text=text, lang="ar", slow=slow).write_to_fp(buf)
    data = buf.getvalue()
    if not data:
        raise RuntimeError("gTTS mengembalikan audio kosong.")
    return data


def _is_valid_audio_bytes(data: bytes) -> bool:
    if not data or len(data) < 300:
        return False
    return data.startswith(b"ID3") or data.startswith(b"RIFF") or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")


def _tts_cache_path(engine: str, voice: str, rate_pct: int, text: str) -> Path:
    digest = hashlib.sha256(f"{engine}|{voice}|{rate_pct}|{text}".encode("utf-8")).hexdigest()[:24]
    return TTS_CACHE_DIR / f"{digest}.mp3"


def synthesize_segment(text: str, voice: str, rate_pct: int, engine: str = "edge") -> tuple[bytes, str]:
    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rate_str = f"{rate_pct:+d}%"

    if engine == "edge":
        cpath = _tts_cache_path("edge", voice, rate_pct, text)
        if cpath.exists():
            cached = cpath.read_bytes()
            if _is_valid_audio_bytes(cached):
                return cached, "edge"
        try:
            data = _run_async(_edge_tts_bytes(text, voice, rate_str))
            if _is_valid_audio_bytes(data):
                cpath.write_bytes(data)
                return data, "edge"
        except Exception:
            engine = "gtts"

    slow_flag = rate_pct <= -15
    cpath = _tts_cache_path("gtts", "ar", int(slow_flag), text)
    if cpath.exists():
        cached = cpath.read_bytes()
        if _is_valid_audio_bytes(cached):
            return cached, "gtts"
    data = _gtts_bytes(text, slow=slow_flag)
    cpath.write_bytes(data)
    return data, "gtts"


def has_audio_merger() -> bool:
    if not shutil.which("ffmpeg"):
        return False
    try:
        import pydub  # noqa: F401
        return True
    except Exception:
        return False


@st.cache_data(ttl=86400, show_spinner=False)
def build_full_dictation_mp3(
    bab: str,
    level_id: str,
    voice: str,
    rate_pct: int,
    repeat_count: int,
    rep_pause_s: int,
    write_pause_s: int,
    engine_pref: str = "edge",
) -> tuple[bytes, str]:
    if not has_audio_merger():
        raise RuntimeError(
            "Penggabungan audio penuh membutuhkan `ffmpeg` (di `packages.txt`) dan `pydub`."
        )

    from pydub import AudioSegment

    cfg = DATA_SOAL[bab]["levels"][level_id]
    item_texts = [it["text"] for it in cfg["items"]]
    muq_bytes, active_engine = synthesize_segment(cfg["muqaddimah_ar"], voice, rate_pct, engine=engine_pref)
    raw_map: dict[str, bytes] = {cfg["muqaddimah_ar"]: muq_bytes}

    ord_labels = [
        f"{cfg['ord_prefix_ar']} {ARABIC_ORD[idx]}" if idx < len(ARABIC_ORD) else f"{cfg['ord_prefix_ar']} {idx + 1}"
        for idx in range(len(item_texts))
    ]
    all_texts = [cfg["penutup_ar"], *ord_labels, *item_texts]
    unique_texts = [t for t in dict.fromkeys(all_texts) if t not in raw_map]

    if unique_texts:
        def _worker(txt: str) -> tuple[str, bytes]:
            data, _used = synthesize_segment(txt, voice, rate_pct, engine=active_engine)
            return txt, data

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for txt, data in pool.map(_worker, unique_texts):
                raw_map[txt] = data

    def to_seg(txt: str) -> AudioSegment:
        return AudioSegment.from_file(io.BytesIO(raw_map[txt]), format="mp3")

    combined = AudioSegment.silent(duration=300)
    combined += to_seg(cfg["muqaddimah_ar"])
    combined += AudioSegment.silent(duration=2500)

    for ord_label, item_text in zip(ord_labels, item_texts):
        combined += to_seg(ord_label)
        combined += AudioSegment.silent(duration=1000)
        item_seg = to_seg(item_text)
        for rep in range(repeat_count):
            combined += item_seg
            if rep < repeat_count - 1:
                combined += AudioSegment.silent(duration=rep_pause_s * 1000)
        combined += AudioSegment.silent(duration=write_pause_s * 1000)

    combined += to_seg(cfg["penutup_ar"])
    combined += AudioSegment.silent(duration=500)

    out = io.BytesIO()
    combined.export(out, format="mp3", bitrate="48k")
    label = f"edge-tts ({voice})" if active_engine == "edge" else "gTTS (Arab)"
    return out.getvalue(), label


@st.cache_data(ttl=86400, show_spinner=False)
def build_single_item_mp3(
    text: str,
    voice: str,
    rate_pct: int,
    repeat_count: int,
    rep_pause_s: int,
    engine_pref: str = "edge",
) -> tuple[bytes, str]:
    raw, used = synthesize_segment(text, voice, rate_pct, engine=engine_pref)
    label = f"edge-tts ({voice})" if used == "edge" else "gTTS (Arab)"
    if repeat_count <= 1 or not has_audio_merger():
        return raw, label

    from pydub import AudioSegment

    seg = AudioSegment.from_file(io.BytesIO(raw), format="mp3")
    silence = AudioSegment.silent(duration=rep_pause_s * 1000)
    combined = AudioSegment.silent(duration=150)
    for rep in range(repeat_count):
        combined += seg
        if rep < repeat_count - 1:
            combined += silence
    combined += AudioSegment.silent(duration=250)

    out = io.BytesIO()
    combined.export(out, format="mp3", bitrate="48k")
    return out.getvalue(), label


def find_external_audio(level_cfg: dict) -> tuple[str | None, str, str]:
    for path in level_cfg["local_audio_candidates"]:
        if os.path.exists(path):
            fmt = "audio/wav" if path.lower().endswith(".wav") else "audio/mp3"
            return "local", path, fmt

    url = get_secret(level_cfg["audio_secret_key"])
    if url:
        if "drive.google.com" in url or re.fullmatch(r"[a-zA-Z0-9_-]{20,}", url):
            drive_id = extract_gdrive_id(url)
            if drive_id:
                audio_bytes, mime = fetch_gdrive_audio(drive_id)
                if audio_bytes:
                    return "bytes", audio_bytes, mime
                return "iframe", f"https://drive.google.com/file/d/{drive_id}/preview", ""
        fmt = "audio/wav" if ".wav" in url.lower() else "audio/mp3"
        return "url", url, fmt

    return None, "", ""


def render_audio_section(bab: str, level_id: str, cfg: dict) -> str:
    st.markdown('<div class="audio-card">', unsafe_allow_html=True)
    st.markdown(f"**🎧 Audio Dikte — {cfg['tab_title']}**")

    ext_kind, ext_data, ext_mime = find_external_audio(cfg)
    status_label = "Generator TTS otomatis"

    with st.expander("⚙️ Pengaturan Suara Otomatis (Opsional)", expanded=False):
        c_v, c_r = st.columns(2)
        with c_v:
            voice_label = st.selectbox("Pilihan Suara Arab:", list(VOICE_OPTIONS.keys()), index=0, key=f"voice_b{bab}_l{level_id}")
        with c_r:
            rate_pct = st.slider("Tempo Baca (%):", -25, 10, -10, 5, key=f"rate_b{bab}_l{level_id}")
        c_rep, c_wp = st.columns(2)
        with c_rep:
            repeat_count = st.number_input("Pengulangan per nomor:", 1, 5, int(cfg["default_repeat"]), 1, key=f"rep_b{bab}_l{level_id}")
        with c_wp:
            write_pause_s = st.slider("Jeda Tulis (detik):", 3, 25, int(cfg["default_write_pause"]), 1, key=f"wpause_b{bab}_l{level_id}")
        voice_code = VOICE_OPTIONS[voice_label]
        rep_pause_s = int(cfg["default_rep_pause"])

    if ext_kind == "local":
        safe_play_audio(ext_data, fmt=ext_mime)
        status_label = f"File lokal ({ext_data})"
    elif ext_kind in ("bytes", "url"):
        safe_play_audio(ext_data, fmt=ext_mime)
        status_label = "Google Drive / URL langsung"
    elif ext_kind == "iframe":
        components.iframe(ext_data, height=84, scrolling=False)
        status_label = "Google Drive (iframe preview)"
    else:
        full_state_key = f"auto_full_audio_b{bab}_l{level_id}"
        c_gen, c_dl = st.columns([2, 1])
        with c_gen:
            gen_clicked = st.button("🔊 Buat & Muat Audio Dikte Lengkap", key=f"btn_gen_full_b{bab}_l{level_id}", use_container_width=True)
        if gen_clicked:
            with st.spinner("Sedang membuat audio dikte..."):
                try:
                    mp3_bytes, engine_used = build_full_dictation_mp3(
                        bab=bab,
                        level_id=level_id,
                        voice=voice_code,
                        rate_pct=int(rate_pct),
                        repeat_count=int(repeat_count),
                        rep_pause_s=rep_pause_s,
                        write_pause_s=int(write_pause_s),
                        engine_pref="edge",
                    )
                    st.session_state[full_state_key] = {"bytes": mp3_bytes, "engine": engine_used}
                except Exception as exc:
                    st.warning(f"Audio penuh belum dapat digabungkan: {exc}")

        saved_full = st.session_state.get(full_state_key)
        if saved_full:
            with c_dl:
                st.download_button(
                    "⬇️ Unduh MP3",
                    data=saved_full["bytes"],
                    file_name=f"bab{bab}_istimai_l{level_id}.mp3",
                    mime="audio/mp3",
                    key=f"dl_full_b{bab}_l{level_id}",
                    use_container_width=True,
                )
            safe_play_audio(saved_full["bytes"], fmt="audio/mp3")
            status_label = f"Auto TTS ({saved_full['engine']})"

    st.markdown("</div>", unsafe_allow_html=True)

    active_item_key = f"active_item_audio_b{bab}_l{level_id}"
    with st.expander("🔁 Putar Ulang Per Nomor", expanded=(ext_kind is None and not has_audio_merger())):
        n_items = len(cfg["items"])
        n_cols = 5 if n_items >= 10 else (4 if n_items >= 4 else 2)
        cols = st.columns(n_cols)
        for idx, item_obj in enumerate(cfg["items"]):
            with cols[idx % n_cols]:
                if st.button(f"No. {idx + 1}", key=f"play_item_b{bab}_l{level_id}_i{idx + 1}", use_container_width=True):
                    with st.spinner(f"Memuat audio No. {idx + 1}..."):
                        try:
                            item_bytes, item_engine = build_single_item_mp3(
                                text=item_obj["text"],
                                voice=voice_code,
                                rate_pct=int(rate_pct),
                                repeat_count=int(repeat_count),
                                rep_pause_s=rep_pause_s,
                                engine_pref="edge",
                            )
                            st.session_state[active_item_key] = {"no": idx + 1, "bytes": item_bytes, "engine": item_engine}
                        except Exception as exc:
                            st.error(f"Gagal memuat suara No. {idx + 1}: {exc}")

        active_item = st.session_state.get(active_item_key)
        if active_item:
            st.markdown(f"**Memutar Nomor {active_item['no']}** *({active_item['engine']})*")
            safe_play_audio(active_item["bytes"], fmt="audio/mp3", autoplay=True)

    return status_label


# ---------------------------------------------------------------------------
# 4. NORMALISASI & EVALUASI ARAB (Mode Ketat Rasm Bab 3)
# ---------------------------------------------------------------------------
HARAKAT_LOOSE_RE = re.compile(r"[\u064B-\u0652\u0670\u0640]")
HARAKAT_STRICT_RE = re.compile(r"[\u064B-\u0652\u0640]")
INVISIBLE_RE = re.compile(r"[\u200B-\u200F\u202A-\u202E\uFEFF]")
PUNCT_CHARS = set(".,،؛;:?؟!()[]\"'«»—-_")


def normalize_arabic(text: str, strict_rasm: bool = False) -> str:
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = INVISIBLE_RE.sub("", cleaned)
    cleaned = (HARAKAT_STRICT_RE if strict_rasm else HARAKAT_LOOSE_RE).sub("", cleaned)
    if not strict_rasm:
        cleaned = cleaned.replace("\u0671", "\u0627")
    cleaned = "".join(" " if ch in PUNCT_CHARS else ch for ch in cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def build_word_diff_html(expected_raw: str, actual_raw: str, strict_rasm: bool = False) -> str:
    exp_words = normalize_arabic(expected_raw, strict_rasm=strict_rasm).split()
    act_words = normalize_arabic(actual_raw, strict_rasm=strict_rasm).split()
    if not act_words:
        return '<span class="w-miss">(kosong)</span>'

    sm = difflib.SequenceMatcher(None, exp_words, act_words)
    parts = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for w in act_words[j1:j2]:
                parts.append(f'<span class="w-ok">{html.escape(w)}</span>')
        elif tag in ("replace", "insert"):
            for w in act_words[j1:j2]:
                parts.append(f'<span class="w-err">{html.escape(w)}</span>')
        elif tag == "delete":
            for w in exp_words[i1:i2]:
                parts.append(f'<span class="w-miss">[{html.escape(w)}]</span>')
    return " ".join(parts)


def score_item(expected_raw: str, actual_raw: str, strict_rasm: bool = False) -> float:
    exp_norm = normalize_arabic(expected_raw, strict_rasm=strict_rasm)
    act_norm = normalize_arabic(actual_raw, strict_rasm=strict_rasm)
    if not act_norm:
        return 0.0
    return round(difflib.SequenceMatcher(None, exp_norm, act_norm).ratio() * 100.0, 1)


def send_to_apps_script(payload: dict) -> tuple[bool, str]:
    url = get_secret("APPS_SCRIPT_URL")
    if not url:
        return False, "APPS_SCRIPT_URL belum diatur di Streamlit Secrets."
    token = get_secret("GSHEET_TOKEN")
    if token:
        payload["token"] = token
    try:
        resp = requests.post(url, json=payload, timeout=12)
        if resp.status_code not in (200, 201):
            return False, f"Gagal mengirim (HTTP {resp.status_code})."
        try:
            body = resp.json()
            if isinstance(body, dict) and str(body.get("status", "")).lower() in ("error", "fail", "failed"):
                return False, f"Apps Script error: {body.get('message', 'unknown')}"
        except ValueError:
            pass
        return True, "Hasil berhasil dikirim ke Google Sheets."
    except Exception as exc:
        return False, f"Gagal koneksi ke Apps Script: {exc}"


# ---------------------------------------------------------------------------
# 5. ANTARMUKA UTAMA
# ---------------------------------------------------------------------------
bab_key = "3"
bab_cfg = DATA_SOAL[bab_key]
default_level = get_param("level", "1")
if default_level not in bab_cfg["levels"]:
    default_level = "1"

st.markdown(
    f"""
    <div class="hero-card">
        <div class="hero-title-ar">خَرِيطَةُ الْإِمْلَاءِ</div>
        <div class="hero-sub-ar">{bab_cfg['judul_ar']} — الْإِمْلَاءُ الِاسْتِمَاعِيُّ</div>
        <p class="hero-sub-id">{bab_cfg['judul_id']}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if "riwayat_b3" not in st.session_state:
    st.session_state.riwayat_b3 = []

with st.sidebar:
    st.header("Pengaturan")
    nama_siswa = st.text_input("Nama / NIM (opsional)", value="")
    strict_rasm = st.checkbox("Mode ketat rasm (jaga alif khanjariyah/هٰذَا)", value=False)
    kirim_sheets = st.checkbox("Kirim rekap ke Google Sheets", value=False)

    st.markdown("---")
    with st.expander("🔐 Mode Admin", expanded=False):
        admin_pw = st.text_input("Password Admin", type="password", key="admin_pw_b3")
        if verify_admin_password(admin_pw):
            st.success("Admin aktif")
            st.write(f"Total submit sesi ini: **{len(st.session_state.riwayat_b3)}**")
            if st.session_state.riwayat_b3:
                st.dataframe(st.session_state.riwayat_b3, use_container_width=True)
                buf_adm = io.StringIO()
                writer_adm = csv.DictWriter(
                    buf_adm,
                    fieldnames=["Waktu", "Nama", "Bab", "Mustawa", "Mode", "Rata-rata (%)"],
                )
                writer_adm.writeheader()
                writer_adm.writerows(st.session_state.riwayat_b3)
                st.download_button(
                    "⬇️ Ekspor CSV Admin",
                    data=buf_adm.getvalue().encode("utf-8-sig"),
                    file_name=f"admin_bab3_istimai_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    key="dl_admin_csv_b3",
                )
            if st.button("🗑️ Reset Riwayat Sesi", key="btn_reset_riwayat_b3"):
                st.session_state.riwayat_b3 = []
                st.rerun()
        elif admin_pw:
            st.error("Password admin salah atau ADMIN_PASSWORD belum diatur di Secrets.")

tab_keys = list(bab_cfg["levels"].keys())
tabs = st.tabs([bab_cfg["levels"][k]["tab_title"] for k in tab_keys])

for tab_obj, level_id in zip(tabs, tab_keys):
    with tab_obj:
        cfg = bab_cfg["levels"][level_id]
        st.markdown(
            f"""
            <div class="info-card">
                <div class="rtl-box"><b>{cfg['label']}</b><br>{cfg['instruksi_ar']}</div>
                <div style="font-size:0.9rem; color:#2b4a46; margin-top:0.4rem;">{cfg['instruksi_id']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        audio_status = render_audio_section(bab_key, level_id, cfg)

        with st.form(key=f"form_b{bab_key}_l{level_id}"):
            jawaban_list = []
            for idx, _item in enumerate(cfg["items"], start=1):
                st.markdown(
                    f'<div class="item-label-ar">{cfg["ord_prefix_ar"]} ({idx})</div>',
                    unsafe_allow_html=True,
                )
                if cfg["tipe"] == "kata":
                    val = st.text_input(
                        label=f"Jawaban {idx}",
                        label_visibility="collapsed",
                        key=f"in_b{bab_key}_l{level_id}_i{idx}",
                        placeholder="اكتب الكلمة هنا...",
                    )
                elif cfg["tipe"] == "kalimat":
                    val = st.text_area(
                        label=f"Jawaban {idx}",
                        label_visibility="collapsed",
                        height=78,
                        key=f"in_b{bab_key}_l{level_id}_i{idx}",
                        placeholder="اكتب الجملة هنا...",
                    )
                else:
                    val = st.text_area(
                        label=f"Jawaban {idx}",
                        label_visibility="collapsed",
                        height=135,
                        key=f"in_b{bab_key}_l{level_id}_i{idx}",
                        placeholder="اكتب الفقرة هنا...",
                    )
                jawaban_list.append(val)

            submitted = st.form_submit_button("✅ إِرْسَالٌ وَتَصْحِيحٌ (Kirim & Periksa)", use_container_width=True)

        if submitted:
            if not any((j or "").strip() for j in jawaban_list):
                st.info("Semua kolom masih kosong—silakan isi jawaban terlebih dahulu sebelum mengirim.")
            total_skor = 0.0
            detail_rows = []
            st.markdown("### 📊 نَتِيجَةُ التَّقْيِيمِ (Hasil Koreksi)")

            for idx, (item_obj, act_txt) in enumerate(zip(cfg["items"], jawaban_list), start=1):
                exp_txt = item_obj["text"]
                rule_txt = item_obj.get("rule", "")
                skor = score_item(exp_txt, act_txt, strict_rasm=strict_rasm)
                total_skor += skor
                detail_rows.append({"id": idx, "skor": skor, "jawaban": act_txt})

                is_ok = skor >= 99.9
                cls_box = "eval-item eval-ok" if is_ok else "eval-item eval-err"
                diff_html = build_word_diff_html(exp_txt, act_txt, strict_rasm=strict_rasm)
                st.markdown(
                    f"""
                    <div class="{cls_box}">
                        <div style="display:flex; justify-content:space-between; font-size:0.88rem; margin-bottom:4px;">
                            <b>Nomor {idx}</b>
                            <span>Akurasi: <b>{skor}%</b></span>
                        </div>
                        <div class="rule-badge">{html.escape(rule_txt)}</div>
                        <div class="rtl-box" style="font-size:1.1rem;"><b>النَّمُوذَجُ:</b> {html.escape(exp_txt)}</div>
                        <div class="rtl-box" style="font-size:1.1rem;"><b>إِجَابَتُكَ:</b> {diff_html}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            rata_rata = round(total_skor / len(cfg["items"]), 1)
            mode_label = "Ketat Rasm" if strict_rasm else "Standar"
            st.success(f"🎯 Rata-rata Akurasi ({cfg['tab_title']}, {mode_label}): **{rata_rata}%** | Sumber audio: {audio_status}")

            catatan = {
                "Waktu": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "Nama": nama_siswa.strip() or "Anonim",
                "Bab": "Bab 3 - Istima'",
                "Mustawa": cfg["tab_title"],
                "Mode": mode_label,
                "Rata-rata (%)": rata_rata,
            }
            st.session_state.riwayat_b3.append(catatan)

            if kirim_sheets:
                ok, msg = send_to_apps_script({**catatan, "detail": detail_rows})
                (st.toast if ok else st.warning)(msg)

if st.session_state.riwayat_b3:
    st.markdown("---")
    st.markdown("#### 📥 Unduh Rekap Hasil Sesi Ini")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["Waktu", "Nama", "Bab", "Mustawa", "Mode", "Rata-rata (%)"])
    writer.writeheader()
    writer.writerows(st.session_state.riwayat_b3)
    st.download_button(
        "⬇️ Download CSV",
        data=buf.getvalue().encode("utf-8-sig"),
        file_name=f"rekap_bab3_istimai_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
    )
