import logging
from datetime import date, datetime

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from appwrite.exception import AppwriteException

from app.models.child_model import ChildModel
from app.models.growth_model import GrowthModel
from app.models.recommendation_model import RecommendationModel
from app.services.gemma_service import (
    generate_adaptive_recommendation_result,
    is_degraded_recommendation,
    recommendation_points,
    recommendation_log_ids,
)
from app.services.age_service import age_in_months
from app.services.growth_validation import (
    parse_weight_kg,
    validate_classification_zscores,
    validate_measurement_values,
)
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
    growth_logs_by_child = GrowthModel.get_by_children(
        child.id for child in docs.rows
    )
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
    pending_log_id = request.args.get("pending_recommendation")
    pending_log = next(
        (log for log in logs.rows if log.id == pending_log_id), None
    )
    recommendation_targets = recommendation_log_ids(
        recommendations.rows, logs.rows
    )
    if pending_log and pending_log.id in recommendation_targets.values():
        pending_log = None
    return render_template(
        "children/growth.html",
        child=child,
        growth_logs=logs.rows,
        growth_chart=build_growth_chart(logs.rows, child.data.get("jenis_kelamin")),
        recommendations=recommendations.rows,
        pending_log=pending_log,
        recommendation_log_ids=recommendation_targets,
        is_degraded_recommendation=is_degraded_recommendation,
        recommendation_points=recommendation_points,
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
        validate_classification_zscores(classification)
        height_result = classification["indikator"].get("pb_tb_u")
        if not height_result:
            raise ValueError("Klasifikasi PB/U atau TB/U tidak tersedia untuk pengukuran ini.")
        status = height_result["category"]
        log = GrowthModel.add_log(
            anak_id=child_id,
            tanggal_ukur=waktu_ukur.isoformat(),
            usia_bulan=usia,
            berat_badan=berat,
            tinggi_badan=tinggi,
            status_stunting=status,
            prediksi_durasi=None,
            posisi_pengukuran=posisi,
        )
        position_saved = log.data.get("posisi_pengukuran") == posisi
        flash(
            (
                f"Pengukuran tersimpan. Gemma sedang menyiapkan rekomendasi untuk status {status}."
                if position_saved else
                f"Pengukuran tersimpan, tetapi posisi ukur belum tersimpan karena kolom Appwrite belum tersedia. Status: {status}."
            ),
            "info",
        )
        return redirect(url_for(
            "children.growth_form", child_id=child_id,
            pending_recommendation=log.id,
        ))
    except (KeyError, TypeError, ValueError) as exc:
        flash(f"Data pengukuran tidak valid: {exc}", "danger")
    except AppwriteException:
        current_app.logger.exception("Appwrite gagal menyimpan pengukuran anak %s", child_id)
        flash("Pengukuran gagal disimpan karena layanan database sedang bermasalah. Coba lagi sebentar.", "danger")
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
        validate_classification_zscores(classification)
        height_result = classification["indikator"].get("pb_tb_u")
        if not height_result:
            raise ValueError("Klasifikasi PB/U atau TB/U tidak tersedia untuk pengukuran ini.")
        status = height_result["category"]
        updated_log = GrowthModel.update_log(
            log.id,
            {
                "tanggal_ukur": tanggal_ukur.isoformat(),
                "usia_bulan": usia,
                "berat_badan": berat,
                "tinggi_badan": tinggi,
                "status_stunting": status,
                "posisi_pengukuran": posisi,
            },
        )
        position_saved = updated_log.data.get("posisi_pengukuran") == posisi

        updated_at = datetime.now().isoformat()
        old_date = log.data.get("tanggal_ukur")
        existing_recommendations = RecommendationModel.get_by_child(child_id).rows
        matching_log_ids = recommendation_log_ids(existing_recommendations, [log])
        matching_recommendation = next(
            (
                item for item in existing_recommendations
                if item.data.get("tanggal") == old_date
                or matching_log_ids.get(item.id) == log.id
            ),
            None,
        )
        if matching_recommendation:
            RecommendationModel.delete(matching_recommendation.id)
        if position_saved:
            flash("Pengukuran diperbarui. Gemma sedang menyiapkan rekomendasi baru.", "success")
        else:
            flash("Pengukuran diperbarui, tetapi posisi ukur belum tersimpan karena kolom Appwrite belum tersedia.", "warning")
        return redirect(url_for(
            "children.growth_form", child_id=child_id,
            pending_recommendation=log.id,
        ))
    except (KeyError, TypeError, ValueError) as exc:
        flash(f"Data pengukuran tidak valid: {exc}", "danger")
    except AppwriteException:
        current_app.logger.exception("Appwrite gagal memperbarui pengukuran %s", log_id)
        flash("Pengukuran gagal diperbarui karena layanan database sedang bermasalah. Coba lagi sebentar.", "danger")
    return redirect(url_for("children.growth_form", child_id=child_id))


@children_bp.post("/<child_id>/growth/<log_id>/recommendation")
@login_required
def generate_recommendation(child_id, log_id):
    """Generate and persist a recommendation only after Gemma succeeds."""
    child = ChildModel.get_by_id(child_id)
    if not child or child.data.get("user_id") != current_user.id:
        return jsonify(error="Data anak tidak ditemukan."), 404
    log = _get_child_log(child_id, log_id)
    if not log:
        return jsonify(error="Data pengukuran tidak ditemukan."), 404
    if not current_app.config.get("GEMINI_API_KEY"):
        return jsonify(error="Layanan AI belum dikonfigurasi di server."), 503

    log_data = log.data
    recommendations = RecommendationModel.get_by_child(child_id).rows
    matching_log_ids = recommendation_log_ids(recommendations, [log])
    existing = next(
        (item for item in recommendations if matching_log_ids.get(item.id) == log.id),
        None,
    )
    if existing and not is_degraded_recommendation(
        existing.data.get("nama_rekomendasi")
    ):
        return jsonify(
            teks=existing.data.get("nama_rekomendasi", ""), saved=True
        )

    try:
        result = generate_adaptive_recommendation_result(
            status=log_data.get("status_stunting", ""),
            age_months=int(log_data["usia_bulan"]),
            weight_kg=float(log_data["berat_badan"]),
            height_cm=float(log_data["tinggi_badan"]),
            gender=int(child.data["jenis_kelamin"]),
        )
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Data pengukuran tidak lengkap untuk membuat rekomendasi."), 400
    except Exception:
        current_app.logger.exception("Gemma recommendation request failed")
        return jsonify(error="Gemma belum merespons. Data pengukuran tetap tersimpan; coba lagi."), 503

    if result.get("degraded"):
        return jsonify(
            error="Gemma belum berhasil memberi rekomendasi. Data pengukuran tetap tersimpan; coba lagi sebentar.",
            retryable=True,
        ), 503

    text = result["teks"]
    try:
        if existing:
            RecommendationModel.update(
                existing.id,
                log_data.get("tanggal_ukur"),
                log_data.get("status_stunting"),
                text,
            )
        else:
            RecommendationModel.create(
                anak_id=child_id,
                tanggal=log_data.get("tanggal_ukur"),
                kategori=log_data.get("status_stunting"),
                nama_rekomendasi=text,
            )
    except Exception:
        current_app.logger.exception("Gemma recommendation generated but not saved")
        return jsonify(
            teks=text,
            saved=False,
            message="Saran berhasil dibuat, tetapi belum tersimpan. Coba muat ulang halaman.",
        )
    return jsonify(teks=text, saved=True)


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
