"""Aggregation router for all v1 domain endpoints."""
from fastapi import APIRouter
from app.api.v1.applicants import router as applicants_router
from app.api.v1.applications import router as applications_router
from app.api.v1.assessments import router as assessments_router
from app.api.v1.audit import router as audit_router
from app.api.v1.auth import router as auth_router
from app.api.v1.consents import router as consents_router
from app.api.v1.document_requests import router as document_requests_router
from app.api.v1.explanations_fairness import explanations_router, fairness_router
from app.api.v1.financial_signals import router as signals_router
from app.api.v1.flexicredit_reports import router as flexicredit_reports_router
from app.api.v1.income import router as income_router
from app.api.v1.simulations import router as simulations_router
from app.api.v1.model_versions import router as model_versions_router
from app.api.v1.monitoring import router as monitoring_router
from app.api.v1.repayment import router as repayment_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.students import router as students_router
from app.api.v1.users import router as users_router
from app.api.v1.affordability import router as affordability_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.operational_alerts import router as operational_alerts_router

v1_router = APIRouter()

# Auth routes: /api/v1/auth
v1_router.include_router(auth_router, prefix="/auth")

# Domain routes
v1_router.include_router(users_router)
v1_router.include_router(applicants_router)
v1_router.include_router(students_router)
v1_router.include_router(applications_router)
v1_router.include_router(consents_router)
v1_router.include_router(signals_router)
v1_router.include_router(income_router)
v1_router.include_router(simulations_router)
v1_router.include_router(affordability_router)
v1_router.include_router(flexicredit_reports_router)
v1_router.include_router(repayment_router)
v1_router.include_router(monitoring_router)
v1_router.include_router(explanations_router)
v1_router.include_router(fairness_router)
v1_router.include_router(assessments_router)
v1_router.include_router(model_versions_router)
v1_router.include_router(reviews_router)
v1_router.include_router(document_requests_router)
v1_router.include_router(audit_router)
v1_router.include_router(operational_alerts_router)
v1_router.include_router(analytics_router, prefix="/analytics")
