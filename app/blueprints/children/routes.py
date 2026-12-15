import logging
from datetime import date, datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.models.child_model import ChildModel
from app.models.growth_model import GrowthModel
from app.models.recommendation_model import RecommendationModel
from app.services.gemma_service import generate_adaptive_recommendation
from app.services.age_service import age_in_months
from app.services.growth_validation import parse_weight_kg, validate_measurement_values
from app.services.dashboard_service import (
    build_growth_chart,
    format_measurement_date,
    format_measurement_value,
)
from ml_handoff.services.rule_engine_service import classify_all

children_bp = Blueprint("children", __name__, url_prefix="/children")


def _get_child_log(child_id, log_id):
    return next(
        (log for log in GrowthModel.get_by_child(child_id).rows if log.id == log_id),
        None,
    )


@children_bp.get("/")
@login_required
def index():
    docs = ChildModel.get_by_user(current_user.id)
    growth_logs_by_child = {
        child.id: GrowthModel.get_by_child(child.id).rows
        for child in docs.rows
    }
    return render_template(
        "children/index.html",
        children=docs.rows,
        growth_logs_by_child=growth_logs_by_child,
        format_measurement_date=format_measurement_date,
        format_measurement_value=format_measurement_value,
    )


@children_bp.get("/new")
@login_required
def new_child():
    return redirect(url_for("dashboard.index", dialog="add-child"))


@children_bp.post("/add")
@login_required
def add_child():
    try:
        tanggal_lahir = date.fromisoformat(request.form["tanggal_lahir"])
        if tanggal_lahir > date.today():
            raise ValueError("tanggal lahir tidak boleh di masa depan")
        child = ChildModel.create(
            current_user.id,
            request.form.get("nama_anak", "").strip(),
            tanggal_lahir.isoformat(),
            int(request.form["jenis_kelamin"]),
        )
        flash("Data anak berhasil ditambahkan. Silakan isi pengukuran pertumbuhan.", "success")
        return redirect(url_for("children.growth_form", child_id=child.id))
    except (KeyError, TypeError, ValueError) as exc:
        flash(f"Data anak tidak valid: {exc}", "danger")
    return redirect(url_for("children.index"))


@children_bp.get("/<child_id>/growth")
@login_required
def growth_form(child_id):
    child = ChildModel.get_by_id(child_id)
    if not child or child.data.get("user_id") != current_user.id:
        flash("Data anak tidak ditemukan.", "danger")
        return redirect(url_for("children.index"))
    try:
        usia_bulan = age_in_months(child.data["tanggal_lahir"], date.today())
    except (KeyError, TypeError, ValueError):
        flash("Tanggal lahir anak tidak valid.", "danger")
        return redirect(url_for("children.index"))
    logs = GrowthModel.get_by_child(child_id)
    recommendations = RecommendationModel.get_by_child(child_id)
    return render_template(
        "children/growth.html",
        child=child,
        growth_logs=logs.rows,
        growth_chart=build_growth_chart(logs.rows),
        recommendations=recommendations.rows,
        usia_bulan=usia_bulan,
        can_measure=0 <= usia_bulan <= 59,
        format_measurement_date=format_measurement_date,
        format_measurement_value=format_measurement_value,
    )


@children_bp.post("/<child_id>/growth")
@login_required
def add_growth_log(child_id):
    child = ChildModel.get_by_id(child_id)
    if not child or child.data.get("user_id") != current_user.id:
        flash("Data anak tidak ditemukan.", "danger")
        return redirect(url_for("children.index"))
    try:
        waktu_ukur = datetime.now()
        usia = age_in_months(child.data["tanggal_lahir"], waktu_ukur.date())
        berat = parse_weight_kg(request.form["berat_badan"])
        tinggi = float(request.form["tinggi_badan"])
        jenis_kelamin = int(child.data["jenis_kelamin"])
        posisi = request.form["posisi_pengukuran"]
        validate_measurement_values(usia, berat, tinggi, jenis_kelamin)
        classification = classify_all(
            usia, jenis_kelamin, tinggi, posisi, berat_kg=berat
        )
        height_result = classification["indikator"].get("pb_tb_u")
        if not height_result:
            raise ValueError("Klasifikasi PB/U atau TB/U tidak tersedia untuk pengukuran ini.")
        status = height_result["category"]
        GrowthModel.add_log(
            anak_id=child_id,
            tanggal_ukur=waktu_ukur.isoformat(),
            usia_bulan=usia,
            berat_badan=berat,
            tinggi_badan=tinggi,
            status_stunting=status,
            prediksi_durasi=None,
        )
        recommendation = generate_adaptive_recommendation(
            status=status,
            age_months=usia,
            weight_kg=berat,
            height_cm=tinggi,
            gender=jenis_kelamin,
        )
        try:
            RecommendationModel.create(
                anak_id=child_id,
                tanggal=waktu_ukur.isoformat(),
                kategori=status,
                nama_rekomendasi=recommendation,
            )
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Rekomendasi Gemma tidak dapat disimpan: %s", exc
            )
        flash(f"Pencatatan berhasil. Status Gizi: {status}", "info")
    except (KeyError, TypeError, ValueError) as exc:
        flash(f"Data pengukuran tidak valid: {exc}", "danger")
    return redirect(url_for("children.growth_form", child_id=child_id))


@children_bp.post("/<child_id>/growth/<log_id>/edit")
@login_required
def edit_growth_log(child_id, log_id):
    child = ChildModel.get_by_id(child_id)
    if not child or child.data.get("user_id") != current_user.id:
        flash("Data anak tidak ditemukan.", "danger")
        return redirect(url_for("children.index"))
    log = _get_child_log(child_id, log_id)
    if not log:
        flash("Data pengukuran tidak ditemukan.", "danger")
        return redirect(url_for("children.growth_form", child_id=child_id))

    try:
        tanggal_ukur = date.fromisoformat(request.form["tanggal_ukur"])
        if tanggal_ukur > date.today():
            raise ValueError("tanggal ukur tidak boleh di masa depan")
        usia = age_in_months(child.data["tanggal_lahir"], tanggal_ukur)
        berat = parse_weight_kg(request.form["berat_badan"])
        tinggi = float(request.form["tinggi_badan"])
        jenis_kelamin = int(child.data["jenis_kelamin"])
        posisi = request.form["posisi_pengukuran"]
        validate_measurement_values(usia, berat, tinggi, jenis_kelamin)
        classification = classify_all(
            usia, jenis_kelamin, tinggi, posisi, berat_kg=berat
        )
        height_result = classification["indikator"].get("pb_tb_u")
        if not height_result:
            raise ValueError("Klasifikasi PB/U atau TB/U tidak tersedia untuk pengukuran ini.")
        status = height_result["category"]
        recommendation = generate_adaptive_recommendation(
            status=status,
            age_months=usia,
            weight_kg=berat,
            height_cm=tinggi,
            gender=jenis_kelamin,
        )
        GrowthModel.update_log(
            log.id,
            {
                "tanggal_ukur": tanggal_ukur.isoformat(),
                "usia_bulan": usia,
                "berat_badan": berat,
                "tinggi_badan": tinggi,
                "status_stunting": status,
            },
        )

        updated_at = datetime.now().isoformat()
        old_date = log.data.get("tanggal_ukur")
        matching_recommendation = next(
            (
                item for item in RecommendationModel.get_by_child(child_id).rows
                if item.data.get("tanggal") == old_date
            ),
            None,
        )
        if matching_recommendation:
            RecommendationModel.update(
                matching_recommendation.id, updated_at, status, recommendation
            )
        else:
            RecommendationModel.create(
                anak_id=child_id,
                tanggal=updated_at,
                kategori=status,
                nama_rekomendasi=recommendation,
            )
        flash("Pengukuran dan rekomendasi berhasil diperbarui.", "success")
    except (KeyError, TypeError, ValueError) as exc:
        flash(f"Data pengukuran tidak valid: {exc}", "danger")
    return redirect(url_for("children.growth_form", child_id=child_id))


@children_bp.post("/<child_id>/growth/<log_id>/delete")
@login_required
def delete_growth_log(child_id, log_id):
    child = ChildModel.get_by_id(child_id)
    if not child or child.data.get("user_id") != current_user.id:
        flash("Data anak tidak ditemukan.", "danger")
        return redirect(url_for("children.index"))
    log = _get_child_log(child_id, log_id)
    if not log:
        flash("Data pengukuran tidak ditemukan.", "danger")
        return redirect(url_for("children.growth_form", child_id=child_id))

    GrowthModel.delete_log(log.id)
    try:
        for recommendation in RecommendationModel.get_by_child(child_id).rows:
            if recommendation.data.get("tanggal") == log.data.get("tanggal_ukur"):
                RecommendationModel.delete(recommendation.id)
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "Rekomendasi untuk pengukuran terhapus tidak dapat dibersihkan: %s",
            type(exc).__name__,
        )
    flash("Pengukuran berhasil dihapus.", "success")
    return redirect(url_for("children.growth_form", child_id=child_id))
