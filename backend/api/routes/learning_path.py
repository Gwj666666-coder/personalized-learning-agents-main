from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from api.deps import get_db
from models.learning_path import LearningPath

router = APIRouter(prefix="/api/path", tags=["学习路径"])


@router.get("")
def get_path(user_id: str, db: Session = Depends(get_db)):
    path = db.query(LearningPath).filter(
        LearningPath.user_id == user_id,
        LearningPath.status == "active",
    ).first()
    if not path:
        return {"found": False, "user_id": user_id}
    return {
        "found": True,
        "id": path.id,
        "steps": path.steps,
        "status": path.status,
        "created_at": path.created_at.isoformat() if path.created_at else None,
    }


@router.post("")
def update_path_status(
    user_id: str,
    status: str = "active",
    db: Session = Depends(get_db),
):
    path = db.query(LearningPath).filter(
        LearningPath.user_id == user_id,
        LearningPath.status == "active",
    ).first()
    if not path:
        return {"found": False}
    path.status = status
    db.commit()
    return {"ok": True, "id": path.id, "status": path.status}
