from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from api.deps import get_db
from models.conversation import Conversation, ChatMessage

router = APIRouter(prefix="/api/conversations", tags=["对话管理"])


@router.get("")
def list_conversations(
    user_id: str,
    limit: int = Query(50, le=100),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": c.id,
                "title": c.title,
                "created_at": c.created_at.replace(tzinfo=timezone.utc).isoformat() if c.created_at else None,
                "updated_at": c.updated_at.replace(tzinfo=timezone.utc).isoformat() if c.updated_at else None,
                "msg_count": db.query(ChatMessage).filter(
                    ChatMessage.conversation_id == c.id
                ).count(),
            }
            for c in convs
        ]
    }


@router.post("")
def create_conversation(user_id: str, title: str = "新对话", db: Session = Depends(get_db)):
    conv = Conversation(user_id=user_id, title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"id": conv.id, "title": conv.title}


@router.get("/{conv_id}/messages")
def get_messages(conv_id: int, db: Session = Depends(get_db)):
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conv_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "items": [
            {"role": m.role, "content": m.content, "id": m.id, "created_at": m.created_at.replace(tzinfo=timezone.utc).isoformat() if m.created_at else None}
            for m in msgs
        ]
    }


@router.post("/{conv_id}/messages")
def add_message(conv_id: int, role: str, content: str, db: Session = Depends(get_db)):
    msg = ChatMessage(conversation_id=conv_id, role=role, content=content)
    db.add(msg)

    conv = db.query(Conversation).get(conv_id)
    if conv:
        if role == "user":
            conv.updated_at = datetime.now(timezone.utc)
            if conv.title == "新对话":
                conv.title = content[:30]

    db.commit()
    return {"ok": True, "id": msg.id}


@router.delete("/{conv_id}")
def delete_conversation(conv_id: int, db: Session = Depends(get_db)):
    db.query(ChatMessage).filter(ChatMessage.conversation_id == conv_id).delete()
    db.query(Conversation).filter(Conversation.id == conv_id).delete()
    db.commit()
    return {"ok": True}


@router.put("/{conv_id}")
def update_conversation(conv_id: int, title: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).get(conv_id)
    if conv:
        conv.title = title
        db.commit()
    return {"ok": True}
