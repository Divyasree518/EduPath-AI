"""Blueprint registration for EduPath AI API routes."""

from backend.routes.auth import auth_bp
from backend.routes.career_routes import career_bp
from backend.routes.dashboard_routes import dashboard_bp
from backend.routes.health_routes import health_bp
from backend.routes.interview_routes import interview_bp
from backend.routes.performance_routes import performance_bp
from backend.routes.resume_routes import resume_bp
from backend.routes.roadmap_routes import roadmap_bp
from backend.routes.skill_gap_routes import skill_gap_bp

ALL_BLUEPRINTS = (
    health_bp,
    auth_bp,
    dashboard_bp,
    resume_bp,
    career_bp,
    performance_bp,
    skill_gap_bp,
    roadmap_bp,
    interview_bp,
)


def register_blueprints(app):
    """Register all modular API blueprints on the Flask application."""
    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)
