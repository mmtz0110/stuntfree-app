"""Application-level validation for every Gemma response.

Prompt instructions are advisory; this module is the enforcement point. Every
model answer passes through a schema check and a clinical-safety check before it
can reach a parent.

Rules enforced here (not in the prompt):
* only the official Rule-Based category may be named
* no invented Z-scores, measurements, thresholds or recovery timelines
* no medication or supplement prescriptions
* structured responses must match an explicit schema
* user-controlled text is cleaned and length-limited before it reaches a prompt

Nothing in this module calls a model. Log lines never contain child data.
"""
from __future__ import annotations

import json
import re
from typing import Any, Iterable

# --------------------------------------------------------------------------- #
# Limits
# --------------------------------------------------------------------------- #
MAX_CHILD_NAME = 60
MAX_ACTION = 200
MAX_MESSAGE = 1000
MAX_CHAT_HISTORY = 20
MAX_FIELD = 600
MAX_LIST_ITEMS = 10

# --------------------------------------------------------------------------- #
# Clinical vocabulary
# --------------------------------------------------------------------------- #
# Every canonical Permenkes label in short form. A response may only use the
# terms contained in the official category it was given.
CATEGORY_TERMS = (
    "sangat pendek",
    "pendek",
    "normal",
    "tinggi",
    "berat badan sangat kurang",
    "berat badan kurang",
    "berat badan normal",
    "risiko berat badan lebih",
    "gizi buruk",
    "gizi kurang",
    "gizi baik",
    "berisiko gizi lebih",
    "gizi lebih",
    "obesitas",
)

NEGATIONS = ("tidak", "bukan", "bkn", "tanpa", "belum", "no", "not", "bukan termasuk")

MEDICATION_TERMS = (
    "antibiotik", "amoksisilin", "paracetamol", "parasetamol", "ibuprofen",
    "sirup obat", "resep obat", "dosis obat", "tablet", "kapsul", "injeksi",
    "suplemen", "multivitamin", "sufor", "susu formula",
)

RECOVERY_CLAIM = re.compile(
    r"(sembuh|pulih|recover|hilang)\s*(dalam|pada)?\s*\d*\s*(hari|minggu|bulan|tahun)?",
    re.IGNORECASE,
)
DURATION_PROMISE = re.compile(
    r"\d+\s*(hari|minggu|bulan|tahun)\s*(lagi|lalu)?\s*(akan|pasti|dijamin)?\s*(sembuh|pulih|normal)",
    re.IGNORECASE,
)
ZSCORE_NUMBER = re.compile(r"\bz[\s-]*score\b[^.\n]{0,25}?([+-]?\d+(?:[.,]\d+)?)", re.IGNORECASE)
RUPIAH = re.compile(r"rp\.?\s*([\d.,]+)", re.IGNORECASE)
UNIT_NUMBER = re.compile(
    r"(?<![\w.])([+-]?\d+(?:[.,]\d+)?)\s*"
    r"(cm|mm|kg|kilogram|gram|sentimeter|meter|bulan|tahun|sd)\b",
    re.IGNORECASE,
)
NUMBER = re.compile(r"(?<![\w.])[+-]?\d+(?:[.,]\d+)?(?![\w])")
URL = re.compile(r"https?://|www\.", re.IGNORECASE)


class AiValidationError(ValueError):
    """Raised when a model answer fails schema or clinical-safety validation."""


# --------------------------------------------------------------------------- #
# Input sanitisation (untrusted -> safe prompt data)
# --------------------------------------------------------------------------- #
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: Any, field: str, max_len: int, required: bool = True) -> str:
    """Type-check, strip control characters and bound the length of user text."""
    if value is None:
        if required:
            raise AiValidationError(f"{field} wajib diisi.")
        return ""
    if not isinstance(value, str):
        raise AiValidationError(f"{field} harus berupa teks.")
    text = _CONTROL.sub(" ", value).strip()
    if required and not text:
        raise AiValidationError(f"{field} tidak boleh kosong.")
    if len(text) > max_len:
        raise AiValidationError(f"{field} terlalu panjang (maks {max_len} karakter).")
    return text


def clean_history(history: Any) -> list[str]:
    """Bound the chat history: count, type and length."""
    if history is None:
        return []
    if not isinstance(history, list):
        raise AiValidationError("riwayat harus berupa daftar teks.")
    return [clean_text(item, "riwayat", MAX_MESSAGE) for item in history[:MAX_CHAT_HISTORY]]


def redact(text: Any, limit: int = 80) -> str:
    """Short, child-data-free string for logs."""
    text = str(text).replace("\n", " ")
    return text[:limit]


# --------------------------------------------------------------------------- #
# Shared clinical checks
# --------------------------------------------------------------------------- #
def _norm_number(token: str) -> str:
    return token.replace(",", ".").lstrip("+")


def _allowed_numbers(context: dict[str, Any]) -> set[str]:
    allowed: set[str] = set()
    for value in context.values():
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, (int, float)):
            allowed.add(_norm_number(str(value)))
            if float(value).is_integer():
                allowed.add(str(int(value)))
        elif isinstance(value, str):
            for token in NUMBER.findall(value):
                allowed.add(_norm_number(token))
    return allowed


def _negated(text: str, index: int, width: int = 22) -> bool:
    window = text[max(0, index - width):index].lower()
    return any(neg in window for neg in NEGATIONS)


def check_categories(text: str, official_category: str | None) -> None:
    """Reject any classification term the rule engine did not produce."""
    if not official_category:
        return
    produced = official_category.lower()
    lowered = text.lower()
    for term in CATEGORY_TERMS:
        start = 0
        while True:
            index = lowered.find(term, start)
            if index < 0:
                break
            start = index + len(term)
            if term in produced or _negated(lowered, index):
                continue
            raise AiValidationError(
                f"Klasifikasi '{term}' tidak berasal dari mesin aturan."
            )


def check_numbers(text: str, context: dict[str, Any], strict: bool) -> None:
    """Reject invented values.

    ``strict`` (clinical text) rejects any unit-bearing number that is not a
    verified value and any unverified decimal. ``strict=False`` (menu, reminder)
    only rejects decimals and Z-score assertions, because portion wording such as
    "2 kali sehari" is legitimate.
    """
    if ZSCORE_NUMBER.search(text):
        allowed_z = _allowed_numbers(context)
        for match in ZSCORE_NUMBER.finditer(text):
            value = _norm_number(match.group(1))
            if value not in allowed_z:
                raise AiValidationError("Z-score tidak boleh dikarang oleh AI.")

    allowed = _allowed_numbers(context)
    for match in RUPIAH.finditer(text):
        value = _norm_number(match.group(1).replace(".", "").replace(",", "."))
        if value not in allowed and str(int(float(value)) if float(value).is_integer() else value) not in allowed:
            raise AiValidationError(f"Nominal '{match.group(0).strip()}' tidak terverifikasi.")

    # Vision/menu labels legitimately contain estimated portions ("8 gram");
    # clinical text may not carry any unverified measurement.
    if strict:
        for match in UNIT_NUMBER.finditer(text):
            value = _norm_number(match.group(1))
            if value not in allowed:
                raise AiValidationError(
                    f"Nilai '{match.group(0).strip()}' tidak ada pada data terverifikasi."
                )
    for token in NUMBER.findall(text):
        normalised = _norm_number(token)
        if "." in normalised and normalised not in allowed:
            raise AiValidationError(f"Angka desimal '{token}' tidak terverifikasi.")


def check_no_recovery_claim(text: str) -> None:
    if DURATION_PROMISE.search(text) or RECOVERY_CLAIM.search(text):
        raise AiValidationError("AI menjanjikan waktu pemulihan; jawaban ditolak.")


def check_no_medication(text: str) -> None:
    lowered = text.lower()
    for term in MEDICATION_TERMS:
        index = lowered.find(term)
        if index >= 0 and not _negated(lowered, index):
            raise AiValidationError(f"AI menyarankan obat/suplemen ('{term}'); ditolak.")


def check_no_urls(text: str) -> None:
    if URL.search(text):
        raise AiValidationError("Tautan tidak diizinkan pada jawaban AI.")


def _check_common(text: str, context: dict[str, Any], official_category: str | None,
                  strict: bool = True) -> None:
    check_no_recovery_claim(text)
    check_no_medication(text)
    check_no_urls(text)
    check_numbers(text, context, strict=strict)
    check_categories(text, official_category)


# --------------------------------------------------------------------------- #
# Schema helpers
# --------------------------------------------------------------------------- #
def _require_object(value: Any, name: str) -> dict:
    if not isinstance(value, dict):
        raise AiValidationError(f"{name} harus berupa objek JSON.")
    return value


def _require_str(obj: dict, key: str, max_len: int = MAX_FIELD) -> str:
    if key not in obj:
        raise AiValidationError(f"Field '{key}' tidak ada.")
    value = obj[key]
    if not isinstance(value, str) or not value.strip():
        raise AiValidationError(f"Field '{key}' harus berupa teks tidak kosong.")
    text = value.strip()
    if len(text) > max_len:
        raise AiValidationError(f"Field '{key}' terlalu panjang.")
    return text


def _require_list(obj: dict, key: str, min_items: int = 0,
                  max_items: int = MAX_LIST_ITEMS) -> list:
    if key not in obj:
        raise AiValidationError(f"Field '{key}' tidak ada.")
    value = obj[key]
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        raise AiValidationError(f"Field '{key}' harus berupa daftar.")
    if not min_items <= len(value) <= max_items:
        raise AiValidationError(f"Field '{key}' harus berisi {min_items}-{max_items} item.")
    out = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise AiValidationError(f"Field '{key}' harus berisi teks.")
        out.append(item.strip())
    return out


def parse_json_object(raw: Any) -> dict:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        raise AiValidationError("Jawaban AI bukan JSON.")
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AiValidationError(f"Jawaban AI bukan JSON valid: {exc.msg}") from exc
    return _require_object(data, "jawaban AI")


# --------------------------------------------------------------------------- #
# Per-function validators
# --------------------------------------------------------------------------- #
def validate_recommendation(raw: Any, context: dict[str, Any]) -> dict:
    """Schema: ringkasan, saran (3), kapan_ke_tenaga_kesehatan, batasan."""
    data = parse_json_object(raw)
    ringkasan = _require_str(data, "ringkasan")
    saran = _require_list(data, "saran", min_items=3, max_items=3)
    if any(len(item) > 55 for item in saran):
        raise AiValidationError("Setiap saran rekomendasi harus maksimal 55 karakter.")
    kapan = _require_str(data, "kapan_ke_tenaga_kesehatan")
    batasan = _require_str(data, "batasan")

    text = " ".join(saran + [ringkasan, kapan, batasan])
    _check_common(text, context, context.get("official_category"), strict=True)
    return {
        "ringkasan": ringkasan,
        "saran": saran,
        "kapan_ke_tenaga_kesehatan": kapan,
        "batasan": batasan,
    }


VISION_FIELDS = (
    "makanan_terdeteksi",
    "estimasi_kalori",
    "estimasi_protein_g",
    "catatan_kecukupan",
    "saran",
)


def validate_vision(raw: Any, context: dict[str, Any]) -> dict:
    """Schema: exactly the five documented fields, all strings."""
    data = parse_json_object(raw)
    missing = [key for key in VISION_FIELDS if key not in data]
    if missing:
        raise AiValidationError(f"Field vision tidak lengkap: {missing}")
    out = {}
    for key in VISION_FIELDS:
        value = data[key]
        if not isinstance(value, str) or not value.strip():
            raise AiValidationError(f"Field '{key}' harus berupa teks tidak kosong.")
        out[key] = value.strip()[:MAX_FIELD]
    _check_common(json.dumps(out, ensure_ascii=False), context,
                  context.get("official_category"), strict=False)
    return out


def validate_menu(raw: Any, context: dict[str, Any]) -> dict:
    """Schema: menu (list of hari/waktu/menu), catatan, batasan."""
    data = parse_json_object(raw)
    items = data.get("menu")
    if not isinstance(items, list) or not items:
        raise AiValidationError("Field 'menu' harus berupa daftar tidak kosong.")
    if len(items) > 8:
        raise AiValidationError("Field 'menu' terlalu panjang.")

    cleaned = []
    for item in items:
        item = _require_object(item, "item menu")
        cleaned.append({
            "waktu": _require_str(item, "waktu", 40),
            "menu": _require_str(item, "menu"),
            "tekstur": _require_str(item, "tekstur", 80),
        })
    catatan = _require_str(data, "catatan")
    batasan = _require_str(data, "batasan")

    text = json.dumps(cleaned, ensure_ascii=False) + " " + catatan + " " + batasan
    _check_common(text, context, context.get("official_category"), strict=False)
    return {"menu": cleaned, "catatan": catatan, "batasan": batasan}


def validate_reminder(raw: Any, context: dict[str, Any]) -> dict:
    """Free text, bounded length, no clinical claims."""
    if isinstance(raw, dict):
        raw = raw.get("pesan", "")
    if not isinstance(raw, str) or not raw.strip():
        raise AiValidationError("Pesan pengingat kosong.")
    text = raw.strip()
    if len(text) > 400:
        raise AiValidationError("Pesan pengingat terlalu panjang.")
    _check_common(text, context, None, strict=False)
    return {"pesan": text}


def validate_chat(raw: Any, context: dict[str, Any]) -> dict:
    """Free text answer, bounded and clinically checked."""
    if isinstance(raw, dict):
        raw = raw.get("balasan", "")
    if not isinstance(raw, str) or not raw.strip():
        raise AiValidationError("Balasan chat kosong.")
    text = raw.strip()
    if len(text) > MAX_FIELD:
        raise AiValidationError("Balasan chat terlalu panjang.")
    _check_common(text, context, context.get("official_category"), strict=True)
    return {"balasan": text}


def safe_fallback(kind: str, reason: str = "") -> dict:
    """Response used when the model is unavailable or its answer is rejected."""
    messages = {
        "rekomendasi": (
            "Saran AI tidak tersedia saat ini. Klasifikasi resmi dari mesin aturan "
            "Permenkes tetap berlaku. Silakan konsultasikan dengan tenaga kesehatan."
        ),
        "chat": (
            "Maaf, asisten AI sedang tidak tersedia. Untuk pertanyaan gizi anak, "
            "silakan konsultasikan dengan tenaga kesehatan terdekat."
        ),
        "vision": (
            "Analisis foto tidak tersedia saat ini. Silakan coba lagi nanti."
        ),
        "menu": (
            "Rencana menu AI tidak tersedia saat ini. Utamakan makanan bergizi "
            "seimbang sesuai usia anak dan konsultasikan dengan tenaga kesehatan."
        ),
        "reminder": (
            "Jangan lupa melakukan tindakan yang sudah dijadwalkan hari ini. "
            "Semangat menjaga tumbuh kembang si kecil!"
        ),
    }
    return {"degraded": True, "reason": reason, "message": messages.get(kind, "AI tidak tersedia.")}
