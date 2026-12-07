from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.db import get_engine

router = APIRouter()


class TenantProfileIn(BaseModel):
    full_name: str = Field(max_length=100)
    unit_id: UUID


@router.post("/profiles", status_code=201)
def create_tenant_profile(body: TenantProfileIn):
    full_name = body.full_name.strip()
    if not full_name:
        raise HTTPException(status_code=400, detail="Full name is required")

    with get_engine().begin() as conn:
        profile = conn.execute(
            text(
                """
                INSERT INTO profiles (id, full_name, role, unit_id)
                SELECT :id, :full_name, 'tenant', id
                FROM units
                WHERE id = :unit_id
                RETURNING id, full_name, role, unit_id
                """
            ),
            {"id": str(uuid4()), "full_name": full_name, "unit_id": str(body.unit_id)},
        ).mappings().one_or_none()

    if profile is None:
        raise HTTPException(status_code=404, detail="Unit not found")
    return dict(profile)
