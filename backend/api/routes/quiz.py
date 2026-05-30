from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from api.deps import get_db
from models.quiz_record import QuizRecord
from models.mistake_question import MistakeQuestion
from services.event_service import emit

router = APIRouter(prefix="/api/quiz", tags=["答题"])


@router.get("/records")
def get_records(user_id: str, db: Session = Depends(get_db)):
    records = (
        db.query(QuizRecord)
        .filter(QuizRecord.user_id == user_id)
        .order_by(QuizRecord.created_at.desc())
        .limit(100)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "resource_id": r.resource_id,
                "score": r.score,
                "time_spent": r.time_spent,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ]
    }


@router.get("/latest")
def get_latest_record(user_id: str, resource_id: int, db: Session = Depends(get_db)):
    r = (
        db.query(QuizRecord)
        .filter(
            QuizRecord.user_id == user_id,
            QuizRecord.resource_id == resource_id,
        )
        .order_by(QuizRecord.created_at.desc())
        .first()
    )
    if not r:
        return {"found": False}
    return {
        "found": True,
        "record": {
            "id": r.id,
            "resource_id": r.resource_id,
            "answers": r.answers,
            "score": r.score,
            "time_spent": r.time_spent,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        },
    }


@router.post("/submit")
async def submit_quiz(
    user_id: str,
    resource_id: int,
    answers: str,
    score: float,
    time_spent: int = 0,
    db: Session = Depends(get_db),
):
    import json
    record = QuizRecord(
        user_id=user_id,
        resource_id=resource_id,
        answers=json.loads(answers),
        score=score,
        time_spent=time_spent,
    )
    db.add(record)
    db.commit()

    # auto add wrong answers to mistake book
    questions = []
    resource = None
    try:
        from models.resource import LearningResource
        resource = db.query(LearningResource).filter(LearningResource.id == resource_id).first()
        questions = (resource.content or {}).get('questions', []) if resource else []
    except Exception:
        questions = []

    submitted_answers = record.answers or {}
    for q in questions:
        qid = q.get('id')
        if qid is None:
            continue
        qid_str = str(qid)
        user_ans = str(submitted_answers.get(qid_str, submitted_answers.get(qid, '')))
        correct_ans = str(q.get('answer', ''))
        if not user_ans or user_ans == correct_ans:
            continue
        exists = (
            db.query(MistakeQuestion)
            .filter(
                MistakeQuestion.user_id == user_id,
                MistakeQuestion.resource_id == resource_id,
                MistakeQuestion.question_id == int(qid),
            )
            .first()
        )
        if exists:
            exists.reason = 'auto_wrong'
            exists.question = q
            exists.user_answer = user_ans
            exists.correct_answer = correct_ans
        else:
            db.add(MistakeQuestion(
                user_id=user_id,
                resource_id=resource_id,
                question_id=int(qid),
                reason='auto_wrong',
                question=q,
                user_answer=user_ans,
                correct_answer=correct_ans,
            ))
    db.commit()

    await emit("quiz.submitted", {
        "user_id": user_id,
        "resource_id": resource_id,
        "score": score,
    })

    return {"ok": True, "id": record.id}
