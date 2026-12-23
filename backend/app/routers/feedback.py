import json

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_connection
from app.models import RecommendationFeedbackRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/feedback", tags=["Feedback das recomendações"])


def _owned_conversation(conn, conversation_id: int, user_id: int):
    row = conn.execute(
        "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
        (conversation_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")


def _feedback_dict(row):
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "message_id": row["message_id"],
        "title_id": row["title_id"],
        "value": row["value"],
        "reason": row["reason"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.post("", status_code=200)
def registrar_feedback(
    data: RecommendationFeedbackRequest,
    usuario: dict = Depends(get_current_user),
):
    """Registra ou atualiza o feedback do usuário para um título recomendado."""
    with get_connection() as conn:
        _owned_conversation(conn, data.conversation_id, usuario["id"])
        message = conn.execute(
            "SELECT role, metadata_json FROM conversation_messages WHERE id = ? AND conversation_id = ?",
            (data.message_id, data.conversation_id),
        ).fetchone()
        if message is None or message["role"] != "assistant":
            raise HTTPException(status_code=404, detail="Mensagem de recomendação não encontrada.")

        try:
            metadata = json.loads(message["metadata_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            metadata = {}
        recommendations = metadata.get("recommendations", []) if isinstance(metadata, dict) else []
        rewatch_recommendations = metadata.get("rewatch_recommendations", []) if isinstance(metadata, dict) else []
        valid_recommendations = list(recommendations or []) + list(rewatch_recommendations or [])
        if not any(isinstance(item, dict) and str(item.get("id")) == data.title_id for item in valid_recommendations):
            raise HTTPException(status_code=422, detail="Este título não está entre as recomendações desta mensagem.")

        conn.execute(
            """
            INSERT INTO recommendation_feedback
                (user_id, conversation_id, message_id, title_id, value, reason)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, message_id, title_id) DO UPDATE SET
                value = excluded.value, reason = excluded.reason, updated_at = CURRENT_TIMESTAMP
            """,
            (usuario["id"], data.conversation_id, data.message_id, data.title_id, data.value, (data.reason or "").strip() or None),
        )
        row = conn.execute(
            """SELECT id, conversation_id, message_id, title_id, value, reason, created_at, updated_at
               FROM recommendation_feedback WHERE user_id = ? AND message_id = ? AND title_id = ?""",
            (usuario["id"], data.message_id, data.title_id),
        ).fetchone()
    return _feedback_dict(row)


@router.get("")
def listar_feedback(
    conversation_id: int = Query(gt=0),
    usuario: dict = Depends(get_current_user),
):
    """Lista feedbacks de uma conversa pertencente ao usuário autenticado."""
    with get_connection() as conn:
        _owned_conversation(conn, conversation_id, usuario["id"])
        rows = conn.execute(
            """SELECT id, conversation_id, message_id, title_id, value, reason, created_at, updated_at
               FROM recommendation_feedback WHERE user_id = ? AND conversation_id = ?
               ORDER BY id ASC""",
            (usuario["id"], conversation_id),
        ).fetchall()
    return {"total": len(rows), "items": [_feedback_dict(row) for row in rows]}
