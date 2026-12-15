import logging

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from app.models.child_model import ChildModel
from app.models.growth_model import GrowthModel
from app.models.recommendation_model import RecommendationModel
from app.services.dashboard_service import build_growth_chart, format_measurement_date

dashboard_bp = Blueprint("dashboard", __name__)
logger = logging.getLogger(__name__)


@dashboard_bp.get("/")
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

    return render_template(
        "dashboard/index.html",
        children=children,
        growth_logs_by_child=growth_logs_by_child,
        selected_child=selected_child,
        selected_child_id=selected_child_id,
        selected_logs=selected_logs,
        selected_recommendations=selected_recommendations,
        growth_chart=build_growth_chart(selected_logs),
        child_count=len(children),
        latest_measurement=format_measurement_date(latest_data.get("tanggal_ukur")),
        risk_count=risk_count,
        recommendation_count=recommendation_count,
        latest_status=latest_status,
        data_error=data_error,
    )
