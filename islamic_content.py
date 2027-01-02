"""Daily Verse (QuranEnc.com) and Daily Hadith (HadeethEnc.com) provider with offline fallback."""

from __future__ import annotations

import datetime as dt
import json
import urllib.request
from dataclasses import dataclass
from typing import Optional

CURATED_VERSES: tuple[tuple[int, int, str, str, str], ...] = (
    (
        2,
        152,
        "فَاذْكُرُونِي أَذْكُرْكُمْ وَاشْكُرُوا لِي وَلَا تَكْفُرُونِ",
        "So remember Me; I will remember you. And be grateful to Me and do not deny Me.",
        "فاذكروني بالطاعة أذكركم بالثواب والمغفرة، واشكروا لي نعمي ولا تجحدوها.",
    ),
    (
        94,
        5,
        "فَإِنَّ مَعَ الْعُسْرِ يُسْرًا",
        "For indeed, with hardship [will be] ease.",
        "فإن مع الضيق والشدة فرجًا وسعةً.",
    ),
    (
        13,
        28,
        "أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ",
        "Unquestionably, by the remembrance of Allah hearts are assured.",
        "ألا بذكر الله وتسبيحه وتلاوة كتابه تسكن القلوب وتطمئن.",
    ),
    (
        2,
        286,
        "لَا يُكَلِّفُ اللَّهُ نَفْسًا إِلَّا وُسْعَهَا",
        "Allah does not charge a soul except [with that within] its capacity.",
        "لا يكلّف الله نفسًا فوق طاقتها.",
    ),
    (
        39,
        53,
        "قُلْ يَا عِبَادِيَ الَّذِينَ أَسْرَفُوا عَلَىٰ أَنفُسِهِمْ لَا تَقْنَطُوا مِن رَّحْمَةِ اللَّهِ",
        "Say, 'O My servants who have transgressed against themselves, do not despair of the mercy of Allah.'",
        "قل يا عبادي الذين أكثروا من الذنوب لا تيأسوا من رحمة الله.",
    ),
)

CURATED_HADITHS: tuple[dict, ...] = (
    {
        "id": "2962",
        "en": {
            "title": "Actions are judged by intentions",
            "hadeeth": "Actions are but by intentions, and every person shall have only that which they intended.",
            "grade": "Sahih",
            "attribution": "Agreed upon (Al-Bukhari and Muslim)",
            "explanation": "This foundational hadith teaches that the validity and reward of every deed depend on the sincerity of the heart's intention for Allah alone.",
        },
        "ar": {
            "title": "إنما الأعمال بالنيات",
            "hadeeth": "إنما الأعمال بالنيات، وإنما لكل امرئ ما نوى.",
            "grade": "صحيح",
            "attribution": "متفق عليه (البخاري ومسلم)",
            "explanation": "هذا الحديث أصل عظيم من أصول الإسلام، يبيّن أن صحة الأعمال وقبولها وثوابها مدارها على إخلاص النية لله تعالى.",
        },
    },
    {
        "id": "3283",
        "en": {
            "title": "The best of you are those who learn and teach the Quran",
            "hadeeth": "The best among you are those who learn the Quran and teach it.",
            "grade": "Sahih",
            "attribution": "Al-Bukhari",
            "explanation": "The Prophet (peace be upon him) highlighted the honor of learning the Book of Allah, understanding it, and teaching it to others.",
        },
        "ar": {
            "title": "خيركم من تعلم القرآن وعلمه",
            "hadeeth": "خيركم من تعلّم القرآن وعلّمه.",
            "grade": "صحيح",
            "attribution": "رواه البخاري",
            "explanation": "يبيّن النبي ﷺ فضل تعلّم القرآن الكريم تلاوةً وفهمًا وعملًا، وتعليمه للناس.",
        },
    },
)


@dataclass(frozen=True)
class DailyVerse:
    surah: int
    ayah: int
    arabic_text: str
    translation_text: str
    source_name: str
    version: str
    attribution_line: str


@dataclass(frozen=True)
class DailyHadith:
    hadith_id: str
    text: str
    grade: str
    takhrij: str
    explanation: str
    attribution_line: str


def _fetch_json(url: str, timeout: float = 4.0) -> Optional[dict]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mihrab/1.1"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def get_daily_verse(lang: str = "en", date: Optional[dt.date] = None) -> DailyVerse:
    """Return the Verse of the Day from QuranEnc.com with offline fallback."""
    d = date or dt.date.today()
    idx = d.toordinal() % len(CURATED_VERSES)
    surah, ayah, ar_fallback, en_fallback, tafsir_fallback = CURATED_VERSES[idx]

    is_ar = lang == "ar"
    key = "arabic_yaseer" if is_ar else "english_saheeh"
    url = f"https://quranenc.com/api/v1/translation/aya/{key}/{surah}/{ayah}"
    data = _fetch_json(url)

    if isinstance(data, dict) and isinstance(data.get("result"), dict):
        res = data["result"]
        ar_text = str(res.get("arabic_text") or ar_fallback).strip()
        tr_text = str(res.get("translation") or (tafsir_fallback if is_ar else en_fallback)).strip()
        version = str(res.get("version") or ("1.0.22" if is_ar else "1.0.0")).strip()
    else:
        ar_text = ar_fallback
        tr_text = tafsir_fallback if is_ar else en_fallback
        version = "1.0.22" if is_ar else "1.0.0"

    if is_ar:
        source_name = "بيان معاني القرآن الكريم باللغة العربية"
        attr = f"{source_name} (الإصدار {version}) · المصدر: QuranEnc.com"
    else:
        source_name = "Saheeh International"
        attr = f"{source_name} (v{version}) · Source: QuranEnc.com"

    return DailyVerse(
        surah=surah,
        ayah=ayah,
        arabic_text=ar_text,
        translation_text=tr_text,
        source_name=source_name,
        version=version,
        attribution_line=attr,
    )


def get_daily_hadith(lang: str = "en", date: Optional[dt.date] = None) -> DailyHadith:
    """Return the Hadith of the Day from HadeethEnc.com with offline fallback."""
    d = date or dt.date.today()
    entry = CURATED_HADITHS[d.toordinal() % len(CURATED_HADITHS)]
    hadith_id = entry["id"]
    is_ar = lang == "ar"
    api_lang = "ar" if is_ar else "en"
    url = f"https://hadeethenc.com/api/v1/hadeeths/one/?language={api_lang}&id={hadith_id}"
    data = _fetch_json(url)

    fallback = entry["ar" if is_ar else "en"]
    if isinstance(data, dict) and data.get("hadeeth"):
        text = str(data.get("hadeeth") or fallback["hadeeth"]).strip()
        grade = str(data.get("grade") or fallback["grade"]).strip()
        takhrij = str(data.get("attribution") or fallback["attribution"]).strip()
        explanation = str(data.get("explanation") or fallback["explanation"]).strip()
    else:
        text = fallback["hadeeth"]
        grade = fallback["grade"]
        takhrij = fallback["attribution"]
        explanation = fallback["explanation"]

    attr = "المصدر: HadeethEnc.com" if is_ar else "Source: HadeethEnc.com"
    return DailyHadith(
        hadith_id=hadith_id,
        text=text,
        grade=grade,
        takhrij=takhrij,
        explanation=explanation,
        attribution_line=attr,
    )
