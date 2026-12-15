"""Loads the four Permenkes surrogate classifiers and exposes one predict call.

These models are a cross-check only. Their output must never replace the
Rule-Based classification, and a model failure must not break any endpoint that
does not depend on them.
"""
from __future__ import annotations

import json
import logging
import os
from functools import lru_cache

import joblib
import numpy as np

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.environ.get(
    "STUNTFREE_CLASSIFIER_DIR",
    os.path.join(BASE_DIR, "machine_learning", "classifiers"),
)
METADATA_PATH = os.path.join(MODEL_DIR, "model_metadata.json")

FILES = {
    "pb_tb_u": "xgb_pbu_tbu.pkl",
    "bb_u": "xgb_bbu.pkl",
    "bb_pb_tb": "xgb_bb_pb_tb.pkl",
    "imt_u": "xgb_imtu.pkl",
}
SEX_CODE = {"female": 0, "male": 1}


class ClassifierUnavailable(RuntimeError):
    """Raised when a model file cannot be loaded."""


def _sex_name(value) -> str:
    text = str(value).strip().lower()
    if text in {"0", "l", "laki-laki", "laki laki", "male", "pria"}:
        return "male"
    if text in {"1", "p", "perempuan", "female", "wanita"}:
        return "female"
    raise ValueError("jenis_kelamin harus 0 (Laki-laki) atau 1 (Perempuan).")


@lru_cache(maxsize=1)
def load_models() -> tuple[dict, dict]:
    """Return (models, metadata). Raises ClassifierUnavailable on any problem."""
    if not os.path.isdir(MODEL_DIR):
        raise ClassifierUnavailable(f"Folder model tidak ditemukan: {MODEL_DIR}")
    try:
        with open(METADATA_PATH, encoding="utf-8") as handle:
            metadata = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise ClassifierUnavailable(f"Metadata model tidak terbaca: {exc}") from exc

    entry_by_task = {spec["task"]: (name, spec) for name, spec in metadata["models"].items()}
    models: dict[str, dict] = {}
    for task, filename in FILES.items():
        if task not in entry_by_task:
            raise ClassifierUnavailable(f"Metadata tidak memuat task {task}.")
        name, spec = entry_by_task[task]
        path = os.path.join(MODEL_DIR, filename)
        if not os.path.exists(path):
            raise ClassifierUnavailable(f"Model tidak ditemukan: {path}")
        try:
            model = joblib.load(path)
        except Exception as exc:  # noqa: BLE001 - corrupt model file
            raise ClassifierUnavailable(f"Model {filename} gagal dimuat: {exc}") from exc
        models[task] = {
            "model": model,
            "features": list(spec["features"]),
            "classes": list(spec["classes"]),
            "file": filename,
            "model_name": name,
        }
    return models, metadata


def status() -> dict:
    """Never-raising availability summary for health endpoints."""
    try:
        models, metadata = load_models()
        return {
            "available": True,
            "model_dir": MODEL_DIR,
            "tasks": {task: {"file": info["file"], "features": info["features"]} for task, info in models.items()},
            "clinically_validated": bool(metadata.get("clinically_validated", False)),
        }
    except ClassifierUnavailable as exc:
        return {"available": False, "model_dir": MODEL_DIR, "error": str(exc),
                "clinically_validated": False}


def predict(usia_bulan, jenis_kelamin, tinggi_cm, berat_kg=None) -> dict:
    """Predict every task whose features are available.

    Raises ``ValueError`` for invalid input and ``ClassifierUnavailable`` when a
    model cannot be loaded.
    """
    try:
        age = int(usia_bulan)
    except (TypeError, ValueError) as exc:
        raise ValueError("usia_bulan harus berupa angka.") from exc
    if not 0 <= age <= 60:
        raise ValueError("usia_bulan harus 0-60.")

    sex = _sex_name(jenis_kelamin)
    height = None if tinggi_cm in (None, "") else float(tinggi_cm)
    weight = None if berat_kg in (None, "") else float(berat_kg)
    if height is not None and not 40 <= height <= 130:
        raise ValueError("tinggi_cm harus 40-130.")
    if weight is not None and not 2 <= weight <= 30:
        raise ValueError("berat_kg harus 2-30.")

    models, _metadata = load_models()
    imt = None
    if height and weight:
        imt = weight / (height / 100.0) ** 2

    features = {
        "usia_bulan": float(age),
        "sex_code": float(SEX_CODE[sex]),
        "tinggi_cm": height,
        "berat_kg": weight,
        "imt": imt,
    }

    predictions: dict[str, dict] = {}
    skipped: dict[str, str] = {}
    for task, info in models.items():
        missing = [f for f in info["features"] if features.get(f) is None]
        if missing:
            skipped[task] = f"fitur tidak tersedia: {', '.join(missing)}"
            continue
        row = np.array([[features[f] for f in info["features"]]], dtype=float)
        try:
            probability = info["model"].predict_proba(row)[0]
            index = int(probability.argmax())
        except Exception as exc:  # noqa: BLE001 - never break the caller
            skipped[task] = f"prediksi gagal: {type(exc).__name__}"
            continue
        predictions[task] = {
            "prediction": info["classes"][index],
            "model_score": round(float(probability[index]), 4),
            "features_used": info["features"],
        }

    return {
        "predictions": predictions,
        "skipped": skipped,
        "role": "cross_check_only",
        "warning": (
            "XGBoost meniru label mesin aturan Permenkes dan hanya dipakai sebagai "
            "pembanding. Bukan diagnosis dan tidak boleh menimpa klasifikasi resmi."
        ),
        "clinically_validated": False,
    }
