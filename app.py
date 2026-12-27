import csv
import difflib
import io
import re
from datetime import datetime

import requests
import streamlit as st

st.set_page_config(
    page_title="خريطة الإملاء - الإملاء الاستماعي (الباب ٣)",
    page_icon="🎧",
    layout="centered",
)

# --- DATA SOAL BAB 3 (الحذف والزيادة) ---
DATA_ISTIMAI = {
    "المستوى ١ (مبتدئ)": {
        "desc": "مفردات وتراكيب إضافية (تُقرأ ٣ مرات)",
        "audio_url": "",  # Isi link MP3 / Drive / GitHub Release jika sudah siap
        "items": [
            {"id": 1, "text": "هٰذَا", "rule": "حذف الألف"},
            {"id": 2, "text": "لٰكِنَّ", "rule": "حذف الألف"},
            {"id": 3, "text": "أُولُو الْعِلْمِ", "rule": "زيادة الواو + إضافة"},
            {"id": 4, "text": "أُولَاتُ الْأَلْبَابِ", "rule": "زيادة الواو"},
            {"id": 5, "text": "عَمْرُو بْنُ الْعَاصِ", "rule": "واو فارقة + حذف همزة ابن"},
            {"id": 6, "text": "عَمْرًا", "rule": "سقوط الواو في النصب"},
            {"id": 7, "text": "مُهَنْدِسُو الشَّرِكَةِ", "rule": "حذف النون للإضافة"},
            {"id": 8, "text": "مِائَةُ طَالِبٍ", "rule": "زيادة الألف"},
            {"id": 9, "text": "لَمْ يَدْعُ", "rule": "حذف حرف العلة للجزم"},
            {"id": 10, "text": "يَدْعُو", "rule": "واو أصلية"},
        ],
    },
    "المستوى ٢ (متوسط)": {
        "desc": "جمل كاملة (تُقرأ مرتين ثم مجزأة)",
        "audio_url": "",
        "items": [
            {"id": 1, "text": "هٰذَا كِتَابُ النَّحْوِ، وَذٰلِكَ مَرْجِعُ الْإِمْلَاءِ.", "rule": "حذف الألف في أسماء الإشارة"},
            {"id": 2, "text": "حَضَرَ مُعَلِّمُو الْمَدْرَسَةِ ثُمَّ خَرَجُوا بَعْدَ الِاجْتِمَاعِ.", "rule": "حذف النون + ألف فارقة"},
            {"id": 3, "text": "رَأَيْتُ عَمْرًا، لٰكِنَّ أَخَاهُ لَمْ يَأْتِ.", "rule": "سقوط واو عمرو + حذف الألف"},
            {"id": 4, "text": "لَا تَنْسَ مَا تَعَلَّمْتَ، فَالْعِلْمُ نُورٌ.", "rule": "حذف حرف العلة"},
        ],
    },
    "المستوى ٣ (متقدم)": {
        "desc": "نصوص أكاديمية (قراءة كاملة ثم مراجعة)",
        "audio_url": "",
        "items": [
            {
                "id": 1,
                "text": "تُعَدُّ مَسَائِلُ الْحَذْفِ وَالزِّيَادَةِ مِنْ أَدَقِّ مَبَاحِثِ الرَّسْمِ الْإِمْلَائِيِّ؛ إِذْ يَظْهَرُ الْفَرْقُ بَيْنَ «عَمْرُو بْنِ الْعَاصِ» وَ«عُمَرَ» عِنْدَ غِيَابِ الشَّكْلِ، كَمَا يَتَأَكَّدُ حَذْفُ النُّونِ فِي «أُولُو الْعِلْمِ» وَ«مُعَلِّمُو الْبَحْثِ» عِنْدَ الْإِضَافَةِ.",
                "rule": "التمييز الإملائي والدلالي للحذف والزيادة",
            },
            {
                "id": 2,
                "text": "وَيَلْزَمُ الْكَاتِبَ التَّفْرِيقُ بَيْنَ وَاوِ الْجَمَاعَةِ الْمَقْرُونَةِ بِالْأَلِفِ الْفَارِقَةِ فِي «كِتَابَةٍ فِعْلِيَّةٍ كَتَبُوا» وَبَيْنَ الْوَاوِ الْأَصْلِيَّةِ الَّتِي تَسْقُطُ جَازِمَةً فِي مِثْلِ «لَمْ يَدْعُ».",
                "rule": "واو الجماعة والألف الفارقة مقابل الواو الأصلية",
            },
        ],
    },
}

# --- CSS TEMA PASTEL MINT & RTL ---
st.markdown(
    """
    <style>
        .stApp { background-color: #FAF9F6; }
        .arabic-title {
            direction: rtl; text-align: center; color: #2B5B6C;
            font-family: 'Amiri', 'Traditional Arabic', serif;
            font-size: 32px; font-weight: bold; margin-bottom: 4px;
        }
        .arabic-subtitle {
            direction: rtl; text-align: center; background-color: #DDF2EE;
            color: #1F4E5F; padding: 6px 18px; border-radius: 20px;
            font-size: 17px; font-weight: bold; display: inline-block;
        }
        .instruction-box {
            direction: rtl; text-align: right; background-color: #F2F7F6;
            border-right: 4px solid #68B0AB; padding: 12px 16px;
            border-radius: 8px; color: #222; font-size: 16px; margin: 14px 0;
        }
        .arabic-card {
            direction: rtl; text-align: right; background: #FFFFFF;
            border-right: 5px solid #68B0AB; border-radius: 10px;
            padding: 14px 18px; margin: 8px 0;
            font-family: 'Amiri', 'Traditional Arabic', serif;
            font-size: 22px; line-height: 2.0; color: #222;
            box-shadow: 0 2px 5px rgba(0,0,0,0.04);
        }
        textarea {
            direction: rtl !important; text-align: right !important;
            font-family: 'Amiri', 'Traditional Arabic', serif !important;
            font-size: 20px !important; line-height: 1.8 !important;
        }
        .tok-ok { background: #E3F6EC; color: #166534; padding: 2px 6px; border-radius: 5px; margin: 0 2px; }
        .tok-miss { background: #FEE2E2; color: #991B1B; padding: 2px 6px; border-radius: 5px; margin: 0 2px; text-decoration: underline; }
        .tok-extra { background: #FEF3C7; color: #92400E; padding: 2px 6px; border-radius: 5px; margin: 0 2px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- FUNGSI NORMALISASI & PENILAIAN ---
HARAKAT_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
PUNCT_CHARS = set('«»"\'،.؛:؟!—-')


def normalisasi_arab(teks: str, abaikan_harakat: bool = True, norm_alif: bool = False) -> str:
    hasil = (teks or "").strip()
    if abaikan_harakat:
        hasil = HARAKAT_RE.sub("", hasil)
    if norm_alif:
        hasil = re.sub(r"[إأآا]", "ا", hasil)
    hasil = "".join(" " if ch in PUNCT_CHARS else ch for ch in hasil)
    return re.sub(r"\s+", " ", hasil).strip()


def nilai_item(target: str, jawaban: str, abaikan_harakat: bool, norm_alif: bool) -> dict:
    t_norm = normalisasi_arab(target, abaikan_harakat, norm_alif)
    j_norm = normalisasi_arab(jawaban, abaikan_harakat, norm_alif)
    skor = round(difflib.SequenceMatcher(None, t_norm, j_norm).ratio() * 100, 1)

    t_kata = t_norm.split()
    j_kata = j_norm.split()
    matcher = difflib.SequenceMatcher(None, t_kata, j_kata)
    tokens = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for w in j_kata[j1:j2]:
                tokens.append(("ok", w))
        elif tag in ("replace", "delete"):
            for w in t_kata[i1:i2]:
                tokens.append(("missing", w))
        if tag in ("replace", "insert"):
            for w in j_kata[j1:j2]:
                tokens.append(("extra", w))
    return {"skor": skor, "tokens": tokens}


def kirim_sheets(payload: dict) -> tuple[bool, str]:
    url = str(st.secrets.get("APPS_SCRIPT_URL", "")).strip()
    if not url:
        return False, "APPS_SCRIPT_URL belum diatur di Secrets."
    token = str(st.secrets.get("GSHEET_TOKEN", "")).strip()
    if token:
        payload["token"] = token
    try:
        resp = requests.post(url, json=payload, timeout=10)
        if resp.status_code in (200, 201):
            return True, "Terkirim ke Google Sheets."
        return False, f"Gagal kirim (HTTP {resp.status_code})."
    except Exception as exc:
        return False, f"Error koneksi: {exc}"


# --- STATE ---
if "riwayat" not in st.session_state:
    st.session_state.riwayat = []

# --- HEADER ---
st.markdown('<div class="arabic-title">خَرِيطَةُ الْإِمْلَاءِ — الْبَابُ الثَّالِثُ</div>', unsafe_allow_html=True)
st.markdown('<div style="text-align:center;"><span class="arabic-subtitle">الْإِمْلَاءُ الِاسْتِمَاعِيُّ (الْحَذْفُ وَالزِّيَادَةُ)</span></div>', unsafe_allow_html=True)
st.markdown(
    """
    <div class="instruction-box">
        <b>التعليمات:</b> اسْتَمِعْ إِلَى الْمَقْطَعِ الصَّوْتِيِّ جَيِّدًا، ثُمَّ اكْتُبْ مَا تَسْمَعُهُ فِي الْخَانَاتِ التَّالِيَةِ دُونَ تَفْعِيلِ التَّصْحِيحِ التِّلْقَائِيِّ.
    </div>
    """,
    unsafe_allow_html=True,
)

# --- SIDEBAR ---
with st.sidebar:
    st.header("Pengaturan")
    nama = st.text_input("Nama / NIM", value="")
    level = st.selectbox("Pilih Mustawa:", list(DATA_ISTIMAI.keys()))
    abaikan_harakat = st.checkbox("Abaikan Harakat saat menilai", value=True)
    norm_alif = st.checkbox("Samakan bentuk Alif/Hamzah (إ أ آ ا)", value=False)
    kirim_otomatis = st.checkbox("Kirim rekap ke Google Sheets", value=False)

level_data = DATA_ISTIMAI[level]
st.subheader(f"{level} — {level_data['desc']}")

# --- PEMUTAR AUDIO (DENGAN FALLBACK) ---
audio_url = level_data.get("audio_url", "").strip()
if audio_url:
    st.audio(audio_url)
else:
    st.info("الصوت غير متاح حاليًا؛ يمكنك رفع ملف MP3 للتجربة أو الاعتماد على الإملاء المباشر من المعلم.")

uploaded_audio = st.file_uploader("Atau unggah audio latihan lokal (MP3/WAV/M4A)", type=["mp3", "wav", "m4a"])
if uploaded_audio is not None:
    st.audio(uploaded_audio)

# --- FORM JAWABAN ---
with st.form(key=f"form_istimai_{level}"):
    jawaban_map = {}
    for item in level_data["items"]:
        idx = item["id"]
        height = 68 if "١" in level else (90 if "٢" in level else 135)
        jawaban_map[idx] = st.text_area(
            f"رقم {idx}:",
            height=height,
            key=f"ist_{level}_{idx}",
            placeholder="اكتب ما تسمعه هنا...",
        )
    submit = st.form_submit_button("✅ تَصْحِيحُ الْإِجَابَةِ", use_container_width=True)

# --- HASIL KOREKSI ---
if submit:
    total = 0.0
    st.markdown("### 📊 النتيجة والتحليل")
    detail_rows = []

    for item in level_data["items"]:
        idx = item["id"]
        target = item["text"]
        jwb = jawaban_map[idx]
        res = nilai_item(target, jwb, abaikan_harakat, norm_alif)
        total += res["skor"]
        detail_rows.append({"id": idx, "skor": res["skor"], "jawaban": jwb})

        label_status = "ممتاز" if res["skor"] == 100 else ("قريب" if res["skor"] >= 80 else "يحتاج مراجعة")
        with st.expander(f"رقم {idx} — {res['skor']}% ({label_status})", expanded=(res["skor"] < 100)):
            st.caption(f"الفكرة الإملائية: {item['rule']}")
            st.markdown(f'<div class="arabic-card"><b>النموذج:</b> {target}</div>', unsafe_allow_html=True)
            spans = [
                f'<span class="{{"ok":"tok-ok","missing":"tok-miss","extra":"tok-extra"}}[st_tok]}">{w}</span>'
                for st_tok, w in res["tokens"]
            ]
            st.markdown(
                f'<div class="arabic-card" style="font-size:20px;">{" ".join(spans) if spans else "<i>(لم يُكتب شيء)</i>"}</div>',
                unsafe_allow_html=True,
            )

    rata = round(total / len(level_data["items"]), 1)
    st.success(f"🎯 المتوسط العام ({level}): {rata}%")

    catatan = {
        "Waktu": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Nama": nama.strip() or "Anonim",
        "Bab": "Bab 3 - Istima'",
        "Mustawa": level,
        "Rata-rata (%)": rata,
    }
    st.session_state.riwayat.append(catatan)

    if kirim_otomatis:
        ok, msg = kirim_sheets({**catatan, "detail": detail_rows})
        (st.toast if ok else st.warning)(msg)

# --- EKSPOR CSV ---
if st.session_state.riwayat:
    st.markdown("---")
    buf = io.StringIO()
    cols = ["Waktu", "Nama", "Bab", "Mustawa", "Rata-rata (%)"]
    writer = csv.DictWriter(buf, fieldnames=cols)
    writer.writeheader()
    writer.writerows(st.session_state.riwayat)
    st.download_button(
        "📥 Unduh Rekap CSV",
        data=buf.getvalue().encode("utf-8-sig"),
        file_name=f"rekap_imla_istimai_bab3_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
    )
