import asyncio
import concurrent.futures
import csv
import difflib
import hashlib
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
                    "هٰذَا",
                    "لٰكِنَّ",
                    "أُولُو الْعِلْمِ",
                    "أُولَاتُ الْأَلْبَابِ",
                    "عَمْرُو بْنُ الْعَاصِ",
                    "عَمْرًا",
                    "مُهَنْدِسُو الشَّرِكَةِ",
                    "مِائَةُ طَالِبٍ",
                    "لَمْ يَدْعُ",
                    "يَدْعُو",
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
                    "هٰذَا كِتَابُ النَّحْوِ، وَذٰلِكَ مَرْجِعُ الْإِمْلَاءِ.",
                    "حَضَرَ مُعَلِّمُو الْمَدْرَسَةِ ثُمَّ خَرَجُوا بَعْدَ الِاجْتِمَاعِ.",
                    "رَأَيْتُ عَمْرًا، لٰكِنَّ أَخَاهُ لَمْ يَأْتِ.",
                    "لَا تَنْسَ مَا تَعَلَّمْتَ، فَالْعِلْمُ نُورٌ.",
import asyncio
import concurrent.futures
import csv
import difflib
import hashlib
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
    .info-card {{
        background-color: {PRIMARY_SOFT};
        border: 1px solid {BORDER_SOFT};
        border-right: 5px solid {PRIMARY};
        border-radius: 12px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 1rem;
    }}
    .warn-pill {{
        background-color: #fff6e5;
        border: 1px solid #f5d28c;
        border-right: 5px solid #e09f2d;
        border-radius: 10px;
        padding: 0.7rem 1rem;
        margin-bottom: 1rem;
        font-size: 0.92rem;
        color: #5c3d00;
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
    "الْحَادِيَةَ عَشْرَةَ",
    "الثَّانِيَةَ عَشْرَةَ",
    "الثَّالِثَةَ عَشْرَةَ",
    "الرَّابِعَةَ عَشْرَةَ",
    "الْخَامِسَةَ عَشْرَةَ",
]

DATA_SOAL = {
    "3": {
        "judul_ar": "الْفَصْلُ الثَّالِثُ: الْحَذْفُ وَالزِّيَادَةُ",
        "judul_id": "Bab 3: Al-Hadzf wa
