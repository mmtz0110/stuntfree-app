"""Growth monitoring tests: math, statuses, history integrity and authorization."""
from datetime import date, timedelta

import pytest

from services.growth_service import (
    DECLINING,
    ESTIMATED,
    INSUFFICIENT_DATA,
    NO_POSITIVE_GROWTH,
    TARGET_REACHED,
    Z_TARGET,
    GrowthDataError,
    compute_tb_u,
    estimate_time_to_target,
    growth_rate,
)


# --------------------------------------------------------------------------- #
# Growth rate
# --------------------------------------------------------------------------- #
class TestGrowthRate:
    def test_positive_rate(self):
        assert growth_rate(-2.8, -2.5, 6.0) == pytest.approx(0.05)

    def test_zero_rate_is_preserved(self):
        assert growth_rate(-2.5, -2.5, 6.0) == 0.0

    def test_negative_rate(self):
        assert growth_rate(-2.0, -2.6, 3.0) == pytest.approx(-0.2)

    def test_zero_interval_rejected(self):
        with pytest.raises(GrowthDataError):
            growth_rate(-2.0, -2.5, 0)

    def test_negative_interval_rejected(self):
        with pytest.raises(GrowthDataError):
            growth_rate(-2.0, -2.5, -1)


# --------------------------------------------------------------------------- #
# Time estimate and status vocabulary
# --------------------------------------------------------------------------- #
class TestEstimate:
    def test_first_measurement_has_no_estimate(self):
        result = estimate_time_to_target(-2.8, None, has_enough_history=False)
        assert result["status"] == INSUFFICIENT_DATA
        assert result["estimated_months"] is None
        assert result["z_target"] == Z_TARGET == -2.0

    def test_positive_rate_gives_estimate(self):
        result = estimate_time_to_target(-2.8, 0.05, has_enough_history=True)
        assert result["status"] == ESTIMATED
        assert result["estimated_months"] == pytest.approx(16.0)
        assert result["growth_rate_unit"] == "SD/month"

    def test_zero_rate_does_not_divide(self):
        result = estimate_time_to_target(-2.5, 0.0, has_enough_history=True)
        assert result["status"] == NO_POSITIVE_GROWTH
        assert result["estimated_months"] is None
        assert result["growth_rate"] == 0.0  # the real 0 is never replaced by 0.1

    def test_negative_rate_gives_no_positive_estimate(self):
        result = estimate_time_to_target(-2.5, -0.1, has_enough_history=True)
        assert result["status"] == DECLINING
        assert result["estimated_months"] is None

    def test_already_at_target(self):
        result = estimate_time_to_target(-2.0, 0.05, has_enough_history=True)
        assert result["status"] == TARGET_REACHED
        assert result["estimated_months"] == 0

    def test_above_target_is_target_reached(self):
        result = estimate_time_to_target(-1.2, -0.3, has_enough_history=True)
        assert result["status"] == TARGET_REACHED
        assert result["estimated_months"] == 0

    def test_missing_rate_with_history_is_insufficient(self):
        result = estimate_time_to_target(-2.8, None, has_enough_history=True)
        assert result["status"] == INSUFFICIENT_DATA
        assert result["estimated_months"] is None


# --------------------------------------------------------------------------- #
# Measurement scoring (rule-based engine)
# --------------------------------------------------------------------------- #
class TestComputeTBU:
    def test_scores_with_rule_engine(self):
        out = compute_tb_u(date(2023, 1, 15), 0, date(2026, 1, 15), 87.0, "berdiri")
        assert out["usia_bulan"] == 36
        assert out["tinggi_terkoreksi_cm"] == pytest.approx(87.0)
        assert out["reference_key"] == "tb_u"
        assert isinstance(out["zscore_tb_u"], float)
        assert out["status_pb_tb_u"]

    def test_recumbent_over_24_months_is_corrected_down(self):
        out = compute_tb_u(date(2023, 1, 15), 0, date(2026, 1, 15), 87.3, "telentang")
        assert out["tinggi_terkoreksi_cm"] == pytest.approx(86.6)

    def test_position_is_required(self):
        with pytest.raises(GrowthDataError, match="posisi"):
            compute_tb_u(date(2023, 1, 15), 0, date(2026, 1, 15), 87.0, None)

    def test_measurement_before_birth_rejected(self):
        with pytest.raises(GrowthDataError):
            compute_tb_u(date(2023, 1, 15), 0, date(2022, 1, 15), 87.0, "berdiri")

    def test_invalid_name_and_height(self):
        with pytest.raises(GrowthDataError):
            compute_tb_u(date(2023, 1, 15), 9, date(2026, 1, 15), 87.0, "berdiri")
        with pytest.raises(GrowthDataError):
            compute_tb_u(date(2023, 1, 15), 0, date(2026, 1, 15), 10.0, "berdiri")


# --------------------------------------------------------------------------- #
# API behaviour
# --------------------------------------------------------------------------- #
def _add(client, child_id, measured, height, position="berdiri", weight=None):
    body = {"tanggal_ukur": measured, "tinggi_cm": height, "posisi_pengukuran": position}
    if weight is not None:
        body["berat_badan"] = weight
    return client.post(f"/api/anak/{child_id}/pengukuran", json=body)
