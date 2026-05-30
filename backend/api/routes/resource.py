from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from api.deps import get_db
from models.resource import LearningResource
from agents.base import AgentState
from agents.content_gen_agent import ContentGenAgent
from agents.mindmap_agent import MindMapAgent
from services.event_service import emit
import asyncio

router = APIRouter(prefix="/api/resources", tags=["资源"])


@router.get("")
def list_resources(
    user_id: str,
    resource_type: str | None = Query(None),
    limit: int = Query(20, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(LearningResource).filter(LearningResource.user_id == user_id)
    if resource_type:
        q = q.filter(LearningResource.resource_type == resource_type)
    resources = q.order_by(LearningResource.created_at.desc()).limit(limit).all()
    return {
        "total": len(resources),
        "items": [
            {
                "id": r.id,
                "resource_type": r.resource_type,
                "title": r.title,
                "content": r.content,
                "tags": r.tags,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in resources
        ],
    }


@router.get("/{resource_id}")
def get_resource(resource_id: int, db: Session = Depends(get_db)):
    resource = db.query(LearningResource).get(resource_id)
    if not resource:
        return {"found": False}
    return {
        "found": True,
        "id": resource.id,
        "resource_type": resource.resource_type,
        "title": resource.title,
        "content": resource.content,
        "tags": resource.tags,
        "created_at": resource.created_at.isoformat() if resource.created_at else None,
    }


@router.post("/generate")
async def generate_resource(
    user_id: str,
    topic: str,
    resource_types: str = "article",
):
    types = [t.strip() for t in resource_types.split(",") if t.strip()]
    if not types:
        types = ["article"]

    async def gen_one(rtype: str):
        state = AgentState(user_id=user_id, user_message=topic, resource_type=rtype)
        if rtype == "mindmap":
            agent = MindMapAgent()
            await agent.process(state)
        else:
            agent = ContentGenAgent()
            state["resource_type"] = rtype
            await agent.process(state)

    await asyncio.gather(*[gen_one(t) for t in types])

    await emit("resource.created", {
        "user_id": user_id,
        "topic": topic,
        "types": types,
    })

    return {"ok": True, "types": types}
