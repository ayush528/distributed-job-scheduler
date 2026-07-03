"""
Project router.
"""
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.common.schemas import PaginatedResponse
from app.db.session import get_db
from app.projects.schemas import ProjectCreate, ProjectResponse, ProjectUpdate
from app.projects.service import ProjectService
from app.users.models import User

router = APIRouter(tags=["Projects"])


@router.post(
    "/organizations/{org_id}/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_project(
    org_id: uuid.UUID,
    body: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    svc = ProjectService(db)
    proj = await svc.create(
        org_id=org_id,
        name=body.name,
        slug=body.slug,
        description=body.description,
        actor=current_user,
    )
    return ProjectResponse.model_validate(proj)


@router.get("/organizations/{org_id}/projects", response_model=PaginatedResponse[ProjectResponse])
async def list_projects(
    org_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = ProjectService(db)
    items, total = await svc.list_by_org(org_id, actor=current_user, limit=limit, offset=offset)
    return PaginatedResponse(
        items=[ProjectResponse.model_validate(p) for p in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    svc = ProjectService(db)
    proj = await svc.get(project_id, actor=current_user)
    return ProjectResponse.model_validate(proj)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: uuid.UUID,
    body: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    svc = ProjectService(db)
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    proj = await svc.update(project_id, actor=current_user, **updates)
    return ProjectResponse.model_validate(proj)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    svc = ProjectService(db)
    await svc.delete(project_id, actor=current_user)
