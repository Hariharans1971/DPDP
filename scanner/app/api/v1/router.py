from fastapi import APIRouter, Depends

from app.api.v1.ai import router as ai_router
from app.api.v1.compliance_ops import router as compliance_ops_router
from app.api.v1.documents import router as documents_router
from app.api.v1.health import router as health_router
from app.api.v1.readiness import router as readiness_router
from app.api.v1.reports import router as reports_router
from app.api.v1.retention import router as retention_router
from app.api.v1.scans import router as scans_router
from app.core.security import verify_internal_api_key

api_v1_router = APIRouter()

# Public health endpoint
api_v1_router.include_router(health_router)

# Protected service endpoints (require valid X-Scanner-Api-Key / Bearer token)
_protected_deps = [Depends(verify_internal_api_key)]
api_v1_router.include_router(scans_router, dependencies=_protected_deps)
api_v1_router.include_router(readiness_router, dependencies=_protected_deps)
api_v1_router.include_router(reports_router, dependencies=_protected_deps)
api_v1_router.include_router(ai_router, dependencies=_protected_deps)
api_v1_router.include_router(documents_router, dependencies=_protected_deps)
api_v1_router.include_router(compliance_ops_router, dependencies=_protected_deps)
api_v1_router.include_router(retention_router, dependencies=_protected_deps)
