"""HTTP endpoints for UAE compliance preparation and review."""

from fastapi import APIRouter, Depends

from .auth import role, staff
from .db import database
from .repository import load, tenant_lock
from .uae_compliance import corporate_tax_foundation, einvoice_readiness


router = APIRouter(prefix='/api/uae-compliance')


@router.get('/corporate-tax-foundation')
def corporate_tax(start: str, end: str, user=Depends(staff), db=Depends(database)):
    role(user, 'admin', 'finance')
    return corporate_tax_foundation(load(db, tenant_lock(db, user.tenant_id)), start, end)


@router.get('/einvoice-readiness')
def einvoice(user=Depends(staff), db=Depends(database)):
    role(user, 'admin', 'finance')
    return einvoice_readiness(load(db, tenant_lock(db, user.tenant_id)))
