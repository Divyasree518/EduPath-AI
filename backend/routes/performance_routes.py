"""Module 3: ML-Based Student Performance Predictor routes."""

from flask import Blueprint, g, request

from backend.services.performance_service import (
    get_model_status,
    get_performance_detail,
    get_performance_history,
    predict_and_save_performance,
)
from backend.utils.auth_helpers import token_required
from backend.utils.responses import APIError, module_status, success_response

performance_bp = Blueprint("performance", __name__, url_prefix="/api/performance")


@performance_bp.get("/status")
def performance_status():
    """Return Student Performance Predictor module readiness."""
    return module_status(
        module_name="Student Performance Predictor",
        summary="Scikit-learn academic performance regression pipeline and MySQL persistence active.",
    )


@performance_bp.get("/model-status")
def performance_model_status():
    """Return Student Performance model metadata and evaluated MAE/RMSE/R2 metrics."""
    status = get_model_status()
    return success_response(data=status, message="Performance model status retrieved")


@performance_bp.post("/predict")
@token_required
def predict_performance():
    """Validate academic features, run trained ML model, and persist prediction in MySQL."""
    payload = request.get_json(silent=True)
    if payload is None:
        raise APIError("Invalid or missing JSON request body.", status_code=400, code="INVALID_JSON")

    result = predict_and_save_performance(g.current_user, payload)
    return success_response(
        data=result,
        message="Academic performance prediction generated and saved",
        status_code=201,
    )


@performance_bp.get("/history")
@token_required
def performance_history():
    """Return all academic performance predictions strictly for the authenticated student."""
    history = get_performance_history(g.current_user["id"])
    return success_response(
        data={"predictions": history, "total": len(history)},
        message="Performance prediction history retrieved",
    )


@performance_bp.get("/<int:prediction_id>")
@token_required
def performance_detail(prediction_id: int):
    """Return a single academic performance prediction owned by the authenticated student."""
    detail = get_performance_detail(g.current_user["id"], prediction_id)
    return success_response(data=detail, message="Performance prediction retrieved")
