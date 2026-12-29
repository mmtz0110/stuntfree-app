import logging

from flask import Blueprint, current_app, render_template, request
from flask_login import current_user, login_required
from itsdangerous import BadData, URLSafeSerializer

from app.models.child_model import ChildModel
from app.models.growth_model import GrowthModel
from app.models.recommendation_model import RecommendationModel
from app.services.appwrite_service import AppwriteConfigurationError
from app.services.gemma_service import (
    gemma_service,
    is_degraded_recommendation,
    recommendation_points,
    recommendation_log_ids,
)
from ml_handoff.services.ai_validation import AiValidationError
from app.services.dashboard_service import (
    build_growth_chart,
    build_recovery_estimate,
    format_measurement_date,
)

dashboard_bp = Blueprint("dashboard", __name__)
logger = logging.getLogger(__name__)


def screening_context():
    return URLSafeSerializer(current_app.secret_key, salt="stuntfree-screening-chat")


@dashboard_bp.post("/dashboard/summary")
@login_required
def summary():
    if not current_app.config.get("GEMINI_API_KEY"):
        return {"error": "Layanan AI belum diaktifkan."}, 503
    data = request.get_json(silent=True)
    token = data.get("screening") if isinstance(data, dict) else None
    if not isinstance(token, str) or len(token) > 1024:
        return {"error": "Pilih hasil skrining terlebih dahulu."}, 400
    try:
        context = screening_context().loads(token)
    except BadData:
        return {"error": "Muat ulang halaman untuk memperbarui hasil skrining."}, 400
    result = gemma_service.screening_summary(**context)
    if result["degraded"]:
        return {"error": result["message"]}, 503
    return result


@dashboard_bp.post("/dashboard/chat")
@login_required
def chat():
    if not current_app.config.get("GEMINI_API_KEY"):
        return {"error": "Asisten AI belum diaktifkan di server."}, 503
    if request.content_length and request.content_length > 32768:
        return {"error": "Pesan terlalu panjang."}, 413
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("message"), str):
        return {"error": "Masukkan pertanyaan dalam bentuk teks."}, 400
    message = data["message"].strip()
    history = data.get("history", [])
    if not message or len(message) > 400 or not isinstance(history, list):
        return {"error": "Gunakan 1–400 karakter untuk pertanyaan."}, 400
    context = None
    if data.get("screening"):
        if not current_app.config.get("LOCAL_PREVIEW") or not isinstance(data["screening"], str):
            return {"error": "Hasil simulasi tidak valid."}, 400
        try:
            context = screening_context().loads(data["screening"])
        except BadData:
            return {"error": "Muat ulang hasil simulasi sebelum bertanya."}, 400
    try:
        result = gemma_service.chat_konsultasi(message, child_context=context, history_list=history[-6:])
    except AiValidationError:
        return {"error": "Pesan tidak dapat diproses. Coba tulis ulang pertanyaan."}, 400
    if result.get("degraded"):
        return {"error": result["message"]}, 503
    return {"answer": result["balasan"]}


@dashboard_bp.get("/")
def home():
    if current_user.is_authenticated:
        return index()
    return landing()


@dashboard_bp.get("/home")
def landing():
    return render_template("home.html")


@dashboard_bp.get("/dashboard")
@login_required
def index():
    children = []
    growth_logs_by_child = {}
    recommendations_by_child = {}
    data_error = False
    try:
        children = ChildModel.get_by_user(current_user.id).rows
        for child in children:
            growth_logs_by_child[child.id] = GrowthModel.get_by_child(child.id).rows
            recommendations_by_child[child.id] = RecommendationModel.get_by_child(child.id).rows
    except AppwriteConfigurationError:
        raise
    except Exception:
        logger.exception("Dashboard data could not be loaded")
        data_error = True

    requested_child_id = request.args.get("child_id")
    selected_child = next(
        (child for child in children if child.id == requested_child_id),
        children[0] if children else None,
    )
    selected_child_id = selected_child.id if selected_child else ""
    selected_logs = growth_logs_by_child.get(selected_child_id, [])
    selected_recommendations = recommendations_by_child.get(selected_child_id, [])
    selected_recommendation_log_ids = recommendation_log_ids(
        selected_recommendations, selected_logs
    )
    latest_log = selected_logs[0] if selected_logs else None
    latest_has_recommendation = bool(
        latest_log
        and latest_log.id in selected_recommendation_log_ids.values()
    )

    latest_logs = [logs[0] for logs in growth_logs_by_child.values() if logs]
    latest_measurement = max(
        latest_logs,
        key=lambda log: str(log.data.get("tanggal_ukur", "")),
        default=None,
    )
    latest_data = latest_measurement.data if latest_measurement else {}
    latest_status = latest_data.get("status_stunting", "")
    status_text = str(latest_status).lower()
    risk_count = sum(
        1
        for logs in growth_logs_by_child.values()
        if logs
        and "pendek" in str(logs[0].data.get("status_stunting", "")).lower()
    )
    recommendation_count = sum(len(items) for items in recommendations_by_child.values())

    screening = None
    if selected_logs:
        measurement = selected_logs[0].data
        age = measurement.get("usia_bulan")
        category = measurement.get("status_stunting")
        if isinstance(age, int) and 0 <= age <= 60 and category:
            screening = screening_context().dumps({"usia_bulan": age, "official_category": category})

    return render_template(
        "dashboard/index.html",
        summary_token=screening,
        children=children,
        growth_logs_by_child=growth_logs_by_child,
        selected_child=selected_child,
        selected_child_id=selected_child_id,
        selected_logs=selected_logs,
        selected_recommendations=selected_recommendations,
        recommendation_log_ids=selected_recommendation_log_ids,
        latest_log=latest_log,
        latest_recommendation_missing=bool(latest_log and not latest_has_recommendation),
        is_degraded_recommendation=is_degraded_recommendation,
        recommendation_points=recommendation_points,
        growth_chart=build_growth_chart(selected_logs, selected_child.data.get("jenis_kelamin") if selected_child else None),
        recovery_estimate=build_recovery_estimate(
            selected_logs, selected_child.data.get("jenis_kelamin") if selected_child else None
        ),
        child_count=len(children),
        latest_measurement=format_measurement_date(latest_data.get("tanggal_ukur")),
        risk_count=risk_count,
        recommendation_count=recommendation_count,
        latest_status=latest_status,
        data_error=data_error,
    )
