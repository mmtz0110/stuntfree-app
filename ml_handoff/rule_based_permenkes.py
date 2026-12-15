"""Rule-based anthropometric calculations using supplied Permenkes No. 2/2020 reference tables.

Important:
- Reference cutoffs are used as supplied; the CSV tables are cross-checked against JSON.
- Z-scores are piecewise-linear estimates between supplied SD cutoffs.
- Values outside -3..+3 SD are linearly extrapolated and explicitly flagged.
- This is an engineering implementation, not a substitute for clinical validation.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SD_COLS = ["sd_minus_3", "sd_minus_2", "sd_minus_1", "median",
           "sd_plus_1", "sd_plus_2", "sd_plus_3"]
SD_LEVELS = [-3., -2., -1., 0., 1., 2., 3.]
AGE_KEYS = {
    "bb_u": "bb_u",
    "imt_u": "imt_u",
    "pb_u": "pb_u",
    "tb_u": "tb_u",
}
LENGTH_KEYS = {"bb_pb": "bb_pb", "bb_tb": "bb_tb"}

@dataclass
class IndicatorResult:
    indicator: str
    z_score_estimate: float
    category: str
    measurement: float
    reference_key: str
    age_months: int | None
    sex: str
    extrapolated: bool
    notes: list[str]

    def to_dict(self):
        return asdict(self)

class PermenkesReferences:
    def __init__(self, age_csv: str | Path, length_csv: str | Path, standards_json: str | Path):
        self.age = pd.read_csv(age_csv)
        self.length = pd.read_csv(length_csv)
        self.standards = json.loads(Path(standards_json).read_text(encoding="utf-8"))
        self.validate()

    def validate(self) -> dict[str, Any]:
        expected = {"age": ["indeks", "jenis_kelamin", "usia_bulan", *SD_COLS],
                    "length": ["indeks", "jenis_kelamin", "panjang_tinggi_cm", *SD_COLS]}
        for name, df in [("age", self.age), ("length", self.length)]:
            missing = [c for c in expected[name] if c not in df.columns]
            if missing:
                raise ValueError(f"Kolom {name} tidak lengkap: {missing}")
            key_cols = expected[name][:3]
            if df.duplicated(key_cols).any():
                raise ValueError(f"Ada kunci duplikat pada tabel {name}")
            if df[SD_COLS].isna().any().any():
                raise ValueError(f"Ada cutoff SD kosong pada tabel {name}")
            vals = df[SD_COLS].to_numpy(dtype=float)
            if not np.all(np.diff(vals, axis=1) > 0):
                raise ValueError(f"Cutoff SD harus meningkat pada setiap baris tabel {name}")

        # Cross-check every CSV cutoff against the matching JSON reference array.
        mismatches = []
        for _, r in self.age.iterrows():
            values = self.standards[r.indeks][r.jenis_kelamin][str(int(r.usia_bulan))]
            if not np.allclose(r[SD_COLS].to_numpy(dtype=float), values, atol=1e-9, rtol=0):
                mismatches.append(("age", r.indeks, r.jenis_kelamin, int(r.usia_bulan)))
        for _, r in self.length.iterrows():
            key = f"{float(r.panjang_tinggi_cm):.1f}"
            values = self.standards[r.indeks][r.jenis_kelamin][key]
            if not np.allclose(r[SD_COLS].to_numpy(dtype=float), values, atol=1e-9, rtol=0):
                mismatches.append(("length", r.indeks, r.jenis_kelamin, key))
        if mismatches:
            raise ValueError(f"CSV dan JSON tidak konsisten; contoh: {mismatches[:5]}")

        if self.standards.get("sd_levels") != SD_LEVELS:
            raise ValueError("sd_levels JSON tidak sama dengan -3,-2,-1,0,1,2,3")
        return {
            "source": self.standards.get("source"),
            "age_rows": int(len(self.age)),
            "length_rows": int(len(self.length)),
            "age_duplicate_keys": int(self.age.duplicated(expected["age"][:3]).sum()),
            "length_duplicate_keys": int(self.length.duplicated(expected["length"][:3]).sum()),
            "csv_json_mismatches": 0,
            "age_ranges": {k: [int(v.usia_bulan.min()), int(v.usia_bulan.max())]
                           for k, v in self.age.groupby("indeks")},
            "length_ranges_cm": {k: [float(v.panjang_tinggi_cm.min()), float(v.panjang_tinggi_cm.max())]
                                 for k, v in self.length.groupby("indeks")},
        }

    def _age_row(self, index: str, sex: str, age_months: int):
        if isinstance(age_months, bool) or int(age_months) != age_months:
            raise ValueError("usia_bulan harus berupa bulan genap yang sudah diselesaikan (integer).")
        rows = self.age[(self.age.indeks == index) &
                        (self.age.jenis_kelamin == sex) &
                        (self.age.usia_bulan == int(age_months))]
        if len(rows) != 1:
            raise ValueError(f"Referensi {index} tidak tersedia untuk {sex}, usia {age_months} bulan.")
        return rows.iloc[0]

    def _length_cutoffs(self, index: str, sex: str, cm: float) -> pd.Series:
        # The reference table is spaced every 0.5 cm; interpolate cutoffs at the
        # measured length/height without rounding the child's measurement.
        rows = self.length[(self.length.indeks == index) &
                           (self.length.jenis_kelamin == sex)].sort_values("panjang_tinggi_cm")
        x = float(cm)
        xs = rows["panjang_tinggi_cm"].to_numpy(dtype=float)
        if x < xs.min() or x > xs.max():
            raise ValueError(f"Pengukuran {x} cm di luar rentang referensi {xs.min()}–{xs.max()} cm untuk {index}.")
        cutoffs = {
            col: float(np.interp(x, xs, rows[col].to_numpy(dtype=float)))
            for col in SD_COLS
        }
        return pd.Series(cutoffs)

    def _score(self, measurement: float, row: pd.Series) -> tuple[float, bool]:
        x = float(measurement)
        cutoffs = row[SD_COLS].to_numpy(dtype=float)
        if not np.isfinite(x):
            raise ValueError("Pengukuran harus berupa angka finite.")
        # Piecewise linear interpolation. Outside table range: extrapolate using edge segment.
        z = float(np.interp(x, cutoffs, SD_LEVELS))
        extrapolated = x < cutoffs[0] or x > cutoffs[-1]
        if x < cutoffs[0]:
            z = -3.0 + (x - cutoffs[0]) * (1.0 / (cutoffs[1] - cutoffs[0]))
        elif x > cutoffs[-1]:
            z = 3.0 + (x - cutoffs[-1]) * (1.0 / (cutoffs[-1] - cutoffs[-2]))
        return z, extrapolated

    def _category(self, threshold_key: str, z: float) -> str:
        # Official boundary convention: < -3; -3 to < -2; -2 to +1
        # (inclusive); then >+1 to +2 (inclusive), etc. The first two
        # boundaries are strict; later upper boundaries are inclusive.
        thresholds = self.standards["thresholds_0_60"][threshold_key]
        for i, (upper, label) in enumerate(thresholds):
            if i < 2:
                if z < float(upper):
                    return label
            elif z <= float(upper):
                return label
        return thresholds[-1][1]

    def _category_from_measurement(self, threshold_key: str, measurement: float,
                                   cutoffs: pd.Series | np.ndarray) -> str:
        """Classify directly against official SD measurement cutoffs.

        This avoids using an interpolated Z-score to decide a category.
        First two lower cutoffs are strict (< -3 and < -2); later upper
        cutoffs are inclusive as written in the Permenkes table.
        """
        values = np.asarray(cutoffs, dtype=float)
        thresholds = self.standards["thresholds_0_60"][threshold_key]
        for i, (upper_sd, label) in enumerate(thresholds):
            upper_sd = float(upper_sd)
            if upper_sd not in SD_LEVELS:
                continue
            cutoff = values[SD_LEVELS.index(upper_sd)]
            if i < 2:
                if float(measurement) < cutoff:
                    return label
            elif float(measurement) <= cutoff:
                return label
        return thresholds[-1][1]

    def result_age(self, indicator: str, age_months: int, sex: str, measurement: float) -> IndicatorResult:
        if sex not in ("male", "female"):
            raise ValueError("sex harus 'male' atau 'female'.")
        row = self._age_row(indicator, sex, age_months)
        z, ext = self._score(measurement, row)
        threshold_key = "pb_tb_u" if indicator in ("pb_u", "tb_u") else indicator
        notes = ["Z-score merupakan estimasi interpolasi dari cutoff SD referensi."]
        if ext:
            notes.append("Pengukuran berada di luar rentang -3 sampai +3 SD; Z-score diekstrapolasi dan bukan nilai presisi resmi.")
        category = self._category_from_measurement(threshold_key, measurement, row[SD_COLS])
        return IndicatorResult(indicator, z, category,
                               float(measurement), indicator, int(age_months), sex, ext, notes)

    def result_length(self, indicator: str, sex: str, measurement_cm: float, weight_kg: float) -> IndicatorResult:
        if sex not in ("male", "female"):
            raise ValueError("sex harus 'male' atau 'female'.")
        if not np.isfinite(weight_kg) or weight_kg <= 0:
            raise ValueError("Berat badan harus lebih besar dari 0 kg.")
        row = self._length_cutoffs(indicator, sex, measurement_cm)
        z, ext = self._score(weight_kg, row)
        notes = ["Z-score merupakan estimasi interpolasi dari cutoff SD referensi."]
        if ext:
            notes.append("Berat berada di luar rentang -3 sampai +3 SD; Z-score diekstrapolasi.")
        category = self._category_from_measurement("bb_pb_tb", weight_kg, row[SD_COLS])
        return IndicatorResult(indicator, z, category,
                               float(weight_kg), indicator, None, sex, ext, notes)

def normalize_measurement(age_months: int, value_cm: float, measured_position: str,
                          correction_cm: float = 0.7) -> tuple[float, str]:
    """Normalize to recumbent length under 24m and standing height at/over 24m.

    Convention encoded from supplied standards metadata: <24m expects recumbent;
    >=24m expects standing. A standing measurement in <24m is increased by 0.7cm;
    a recumbent measurement in >=24m is decreased by 0.7cm.
    """
    if measured_position not in ("recumbent", "standing"):
        raise ValueError("measured_position harus 'recumbent' atau 'standing'.")
    if not np.isfinite(value_cm) or value_cm <= 0:
        raise ValueError("Panjang/tinggi harus lebih besar dari 0 cm.")
    # Permenkes uses PB for 0-24 months and TB for ages above 24 months.
    expected = "recumbent" if int(age_months) <= 24 else "standing"
    if measured_position == expected:
        return float(value_cm), "Tidak ada koreksi posisi."
    if expected == "recumbent" and measured_position == "standing":
        return round(float(value_cm) + correction_cm, 4), "Ditambah 0,7 cm: berdiri dikonversi ke panjang terlentang."
    return round(float(value_cm) - correction_cm, 4), "Dikurangi 0,7 cm: terlentang dikonversi ke tinggi berdiri."

def calculate_bmi(weight_kg: float, height_cm: float) -> float:
    if not np.isfinite(weight_kg) or weight_kg <= 0:
        raise ValueError("Berat badan harus lebih besar dari 0 kg.")
    if not np.isfinite(height_cm) or height_cm <= 0:
        raise ValueError("Tinggi/panjang harus lebih besar dari 0 cm.")
    return float(weight_kg / ((height_cm / 100.0) ** 2))

def calculate_all(refs: PermenkesReferences, age_months: int, sex: str, weight_kg: float,
                  length_height_cm: float, measured_position: str) -> dict[str, Any]:
    corrected_cm, correction_note = normalize_measurement(
        age_months, length_height_cm, measured_position,
        float(refs.standards.get("supine_standing_correction_cm", 0.7)))
    age_index = "pb_u" if age_months <= 24 else "tb_u"
    length_index = "bb_pb" if age_months <= 24 else "bb_tb"
    bmi = calculate_bmi(weight_kg, corrected_cm)
    results = {
        "bb_u": refs.result_age("bb_u", age_months, sex, weight_kg).to_dict(),
        "pb_tb_u": refs.result_age(age_index, age_months, sex, corrected_cm).to_dict(),
        "bb_pb_tb": refs.result_length(length_index, sex, corrected_cm, weight_kg).to_dict(),
        "imt_u": refs.result_age("imt_u", age_months, sex, bmi).to_dict(),
    }
    return {
        "source": refs.standards.get("source"),
        "input": {"age_months": age_months, "sex": sex, "weight_kg": weight_kg,
                  "measured_cm": length_height_cm, "measured_position": measured_position},
        "normalized_length_height_cm": corrected_cm,
        "bmi": bmi,
        "measurement_note": correction_note,
        "indicators": results,
        "disclaimer": "Hasil ini adalah estimasi berbasis tabel referensi yang diberikan. Verifikasi klinis dan audit regulasi tetap diperlukan."
    }



def audit_growth_increment_tables(standards_json: str | Path,
                                  growth_reference_json: str | Path) -> dict[str, Any]:
    """Compare increment arrays in supplied JSON against transcribed official 3m tables."""
    supplied = json.loads(Path(standards_json).read_text(encoding="utf-8"))
    official = json.loads(Path(growth_reference_json).read_text(encoding="utf-8"))
    weight_mismatches = []
    height_mismatches = []
    for interval, row in official["weight_gain_grams"].items():
        expected = [row["male"], row["female"]]
        actual = supplied.get("weight_inc_3m", {}).get(interval)
        if actual != expected:
            weight_mismatches.append({"interval": interval, "supplied": actual, "official": expected})
    for interval, row in official["length_height_gain_cm"].items():
        expected = [row["male"], row["female"]]
        actual = supplied.get("height_inc_3m", {}).get(interval)
        if actual != expected:
            height_mismatches.append({"interval": interval, "supplied": actual, "official": expected})
    return {
        "source": official["source"],
        "weight_3m_mismatch_count": len(weight_mismatches),
        "height_3m_mismatch_count": len(height_mismatches),
        "weight_3m_mismatches": weight_mismatches,
        "height_3m_mismatches": height_mismatches,
        "warning": "Jangan gunakan standards.json weight_inc_3m sebelum diperbaiki; gunakan growth_increment_3m_official.json."
            if weight_mismatches else None
    }

def monitor_growth_3m(age_start_months: int, age_end_months: int, sex: str,
                     weight_start_kg: float, weight_end_kg: float,
                     length_height_start_cm: float, length_height_end_cm: float,
                     growth_reference_json: str | Path) -> dict[str, Any]:
    """Compare observed 3-month gains to Permenkes increment tables (0-24 months).

    Length/height inputs must already be normalized using the child's age and
    measurement position correction. This is a reference comparison, not a diagnosis.
    """
    if sex not in ("male", "female"):
        raise ValueError("sex harus 'male' atau 'female'.")
    if int(age_start_months) != age_start_months or int(age_end_months) != age_end_months:
        raise ValueError("Usia harus dalam bulan penuh.")
    if int(age_end_months) - int(age_start_months) != 3:
        raise ValueError("Standar ini hanya untuk interval tepat 3 bulan penuh.")
    if not (0 <= int(age_start_months) <= 21):
        raise ValueError("Standar increment 3 bulan hanya tersedia untuk usia awal 0-21 bulan.")
    vals = [weight_start_kg, weight_end_kg, length_height_start_cm, length_height_end_cm]
    if not all(np.isfinite(v) for v in vals):
        raise ValueError("Semua pengukuran harus berupa angka finite.")
    if weight_start_kg <= 0 or weight_end_kg <= 0 or length_height_start_cm <= 0 or length_height_end_cm <= 0:
        raise ValueError("Berat dan panjang/tinggi harus lebih besar dari 0.")
    reference = json.loads(Path(growth_reference_json).read_text(encoding="utf-8"))
    key = f"{int(age_start_months)}-{int(age_end_months)}"
    if key not in reference["weight_gain_grams"] or key not in reference["length_height_gain_cm"]:
        raise ValueError(f"Interval {key} tidak tersedia pada tabel increment.")
    expected_weight_g = float(reference["weight_gain_grams"][key][sex])
    expected_length_cm = float(reference["length_height_gain_cm"][key][sex])
    actual_weight_g = (float(weight_end_kg) - float(weight_start_kg)) * 1000.0
    actual_length_cm = float(length_height_end_cm) - float(length_height_start_cm)
    return {
        "source": reference["source"],
        "interval_months": 3,
        "age_interval": key,
        "sex": sex,
        "observed": {
            "weight_gain_grams": actual_weight_g,
            "length_height_gain_cm": actual_length_cm,
        },
        "reference": {
            "weight_gain_grams": expected_weight_g,
            "length_height_gain_cm": expected_length_cm,
        },
        "below_reference": {
            "weight_gain": actual_weight_g < expected_weight_g,
            "length_height_gain": actual_length_cm < expected_length_cm,
        },
        "interpretation": (
            "Ada kenaikan di bawah nilai increment referensi; perlu evaluasi tenaga kesehatan."
            if actual_weight_g < expected_weight_g or actual_length_cm < expected_length_cm
            else "Kenaikan tidak berada di bawah nilai increment referensi pada interval ini; tetap nilai grafik dan seluruh indeks."
        ),
        "disclaimer": "Perbandingan increment bukan diagnosis dan tidak menggantikan penilaian grafik/tren serta pemeriksaan tenaga kesehatan."
    }

def main():
    parser = argparse.ArgumentParser(description="Audit referensi dan hitung indikator antropometri berbasis tabel Permenkes.")
    parser.add_argument("--age", required=True)
    parser.add_argument("--length", required=True)
    parser.add_argument("--standards", required=True)
    parser.add_argument("--growth-increment", default=None,
                        help="JSON increment 3 bulan yang sudah ditranskripsi dari lampiran resmi")
    parser.add_argument("--output", default="reference_audit.json")
    args = parser.parse_args()
    refs = PermenkesReferences(args.age, args.length, args.standards)
    report = refs.validate()
    if args.growth_increment:
        report["growth_increment_audit"] = audit_growth_increment_tables(
            args.standards, args.growth_increment
        )
    report["limitations"] = [
        "Konsistensi CSV terhadap JSON diperiksa; ini bukan pembuktian independen terhadap lampiran resmi.",
        "Z-score adalah estimasi interpolasi linear dari cutoff SD yang diberikan.",
        "Ekstrapolasi di luar -3 sampai +3 SD diberi flag.",
        "Koreksi 0,7 cm diterapkan berdasarkan usia dan posisi pengukuran; pastikan prosedur lapangan sesuai regulasi."
    ]
    Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\\nAudit tersimpan: {args.output}")

if __name__ == "__main__":
    main()
