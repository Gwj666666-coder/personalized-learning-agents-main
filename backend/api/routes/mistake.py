from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from api.deps import get_db
from models.mistake_question import MistakeQuestion

router = APIRouter(prefix="/api/mistakes", tags=["错题本"])


@router.get("")
def list_mistakes(user_id: str, db: Session = Depends(get_db)):
    items = (
        db.query(MistakeQuestion)
        .filter(MistakeQuestion.user_id == user_id)
        .order_by(MistakeQuestion.created_at.desc())
        .limit(500)
        .all()
    )
    return {
        "total": len(items),
        "items": [
            {
                "id": x.id,
                "resource_id": x.resource_id,
                "question_id": x.question_id,
                "reason": x.reason,
                "question": x.question,
                "user_answer": x.user_answer,
                "correct_answer": x.correct_answer,
                "created_at": x.created_at.isoformat() if x.created_at else None,
            }
            for x in items
        ],
    }


@router.post("/add")
def add_mistake(
    user_id: str,
    resource_id: int,
    question_id: int,
    reason: str,
    question: str,
    user_answer: str,
    correct_answer: str,
    db: Session = Depends(get_db),
):
    import json

    exists = (
        db.query(MistakeQuestion)
        .filter(
            MistakeQuestion.user_id == user_id,
            MistakeQuestion.resource_id == resource_id,
            MistakeQuestion.question_id == question_id,
        )
        .first()
    )
    if exists:
        exists.reason = reason
        exists.question = json.loads(question)
        exists.user_answer = user_answer
        exists.correct_answer = correct_answer
        db.commit()
        db.refresh(exists)
        return {"ok": True, "id": exists.id, "updated": True}

    item = MistakeQuestion(
        user_id=user_id,
        resource_id=resource_id,
        question_id=question_id,
        reason=reason,
        question=json.loads(question),
        user_answer=user_answer,
        correct_answer=correct_answer,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"ok": True, "id": item.id, "updated": False}


@router.delete("/{mistake_id}")
def delete_mistake(mistake_id: int, user_id: str, db: Session = Depends(get_db)):
    item = (
        db.query(MistakeQuestion)
        .filter(MistakeQuestion.id == mistake_id, MistakeQuestion.user_id == user_id)
        .first()
    )
    if not item:
        return {"ok": True, "deleted": False}
    db.delete(item)
    db.commit()
    return {"ok": True, "deleted": True}


@router.delete("")
def clear_mistakes(user_id: str, db: Session = Depends(get_db)):
    n = db.query(MistakeQuestion).filter(MistakeQuestion.user_id == user_id).delete()
    db.commit()
    return {"ok": True, "deleted": n}
