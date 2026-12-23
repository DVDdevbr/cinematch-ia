import json
import logging


from fastapi import APIRouter, Depends, HTTPException, Request, status
from app.limiter import limiter

from app.database import get_connection
from app.models import ConversationCreateRequest, ConversationMessageRequest
from app.routers.catalog import load_catalog
from app.services.chat_service import generate_chat_reply
from app.security import get_current_user

router = APIRouter(prefix="/api/conversations", tags=["Conversas com a IA"])


def _owned_conversation(conn, conversation_id: int, user_id: int):
    row = conn.execute(
        "SELECT id, user_id, title, status, summary, created_at, updated_at "
        "FROM conversations WHERE id = ? AND user_id = ?",
        (conversation_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")
    return row


def _message_dict(row):
    metadata = None
    if row["metadata_json"]:
        try:
            metadata = json.loads(row["metadata_json"])
        except (TypeError, json.JSONDecodeError):
            metadata = None
    return {
        "id": row["id"],
        "role": row["role"],
        "content": row["content"],
        "metadata": metadata,
        "created_at": row["created_at"],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def criar_conversa(
    data: ConversationCreateRequest, usuario: dict = Depends(get_current_user)
):
    title = data.title.strip() or "Nova conversa"
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO conversations (user_id, title) VALUES (?, ?)",
            (usuario["id"], title),
        )
        conversation_id = cursor.lastrowid
        row = _owned_conversation(conn, conversation_id, usuario["id"])
    return dict(row)


@router.get("")
def listar_conversas(usuario: dict = Depends(get_current_user)):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT c.id, c.title, c.status, c.summary, c.created_at, c.updated_at,
                   COUNT(m.id) AS message_count
            FROM conversations c
            LEFT JOIN conversation_messages m ON m.conversation_id = c.id
            WHERE c.user_id = ?
            GROUP BY c.id
            ORDER BY c.updated_at DESC, c.id DESC
            LIMIT 100
            """,
            (usuario["id"],),
        ).fetchall()
    return {"total": len(rows), "items": [dict(row) for row in rows]}


@router.get("/{conversation_id}")
def consultar_conversa(
    conversation_id: int, usuario: dict = Depends(get_current_user)
):
    with get_connection() as conn:
        conversa = _owned_conversation(conn, conversation_id, usuario["id"])
        mensagens = conn.execute(
            """
            SELECT id, role, content, metadata_json, created_at
            FROM conversation_messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,),
        ).fetchall()
    return {**dict(conversa), "messages": [_message_dict(row) for row in mensagens]}


def _load_chat_preferences(user_id: int, catalog: list[dict]):
    """Carrega todos os sinais persistidos que pertencem ao usuário autenticado."""
    catalog_by_id = {str(item["id"]): item for item in catalog}
    with get_connection() as conn:
        favorite_rows = conn.execute(
            "SELECT title_id FROM favorites WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        watched_rows = conn.execute(
            "SELECT title_id FROM watched_titles WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        saved_rows = conn.execute(
            "SELECT title_id FROM saved_titles WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        rating_rows = conn.execute(
            "SELECT title_id, score, comment FROM ratings WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        feedback_rows = conn.execute(
            """SELECT title_id, value, reason, updated_at
               FROM recommendation_feedback WHERE user_id = ?
               ORDER BY updated_at DESC, id DESC LIMIT 200""",
            (user_id,),
        ).fetchall()
        recent_message_rows = conn.execute(
            """SELECT m.content FROM conversation_messages m
               JOIN conversations c ON c.id = m.conversation_id
               WHERE c.user_id = ? AND m.role = 'user'
               ORDER BY m.id DESC LIMIT 30""",
            (user_id,),
        ).fetchall()

    favorite_ids = [str(row["title_id"]) for row in favorite_rows]
    favorites = [catalog_by_id[title_id] for title_id in favorite_ids if title_id in catalog_by_id]
    return {
        "favorite_ids": favorite_ids,
        "favorites": favorites,
        "watched_ids": [str(row["title_id"]) for row in watched_rows],
        "saved_ids": [str(row["title_id"]) for row in saved_rows],
        "ratings": [dict(row) for row in rating_rows],
        "feedback": [dict(row) for row in feedback_rows],
        "recent_user_messages": [str(row["content"]) for row in reversed(recent_message_rows)],
    }


@router.post("/{conversation_id}/chat")
@limiter.limit("20/minute")
def enviar_mensagem_chat(
    request: Request,
    conversation_id: int,
    data: ConversationMessageRequest,
    usuario: dict = Depends(get_current_user),
):
    """Gera resposta contextual da Gemini e persiste as duas mensagens."""
    content = data.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="A mensagem não pode estar vazia.")

    with get_connection() as conn:
        conversa = _owned_conversation(conn, conversation_id, usuario["id"])
        if conversa["status"] != "active":
            raise HTTPException(status_code=409, detail="Esta conversa já foi encerrada.")
        history_rows = conn.execute(
            """
            SELECT role, content, metadata_json FROM conversation_messages
            WHERE conversation_id = ? ORDER BY id DESC LIMIT 20
            """,
            (conversation_id,),
        ).fetchall()
    history = []
    for row in reversed(history_rows):
        item = {"role": row["role"], "content": row["content"]}
        if row["metadata_json"]:
            try:
                item["metadata"] = json.loads(row["metadata_json"])
            except (TypeError, json.JSONDecodeError):
                item["metadata"] = None
        history.append(item)

    try:
        catalog = load_catalog()
        user_profile = _load_chat_preferences(usuario["id"], catalog)
        answer = generate_chat_reply(
            content, history, catalog, user_profile=user_profile
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        logging.exception("Erro ao gerar resposta para o chat CineMatch")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Não foi possível obter uma resposta da IA ({type(exc).__name__}).",
        ) from exc

    metadata_json = json.dumps(
        {
            "recommendations": answer.get("recommendations", []),
            "rewatch_recommendations": answer.get("rewatch_recommendations", []),
            "personalization": answer.get("personalization", {}),
        },
        ensure_ascii=False,
    )
    with get_connection() as conn:
        conversa = _owned_conversation(conn, conversation_id, usuario["id"])
        if conversa["status"] != "active":
            raise HTTPException(status_code=409, detail="Esta conversa foi encerrada enquanto a IA respondia.")
        user_cursor = conn.execute(
            "INSERT INTO conversation_messages (conversation_id, role, content) VALUES (?, 'user', ?)",
            (conversation_id, content),
        )
        assistant_cursor = conn.execute(
            """INSERT INTO conversation_messages
               (conversation_id, role, content, metadata_json)
               VALUES (?, 'assistant', ?, ?)""",
            (conversation_id, answer["message"], metadata_json),
        )
        # A primeira mensagem também vira o título da conversa, sem substituir títulos editados.
        existing_count = conn.execute(
            "SELECT COUNT(*) AS total FROM conversation_messages WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()["total"]
        if existing_count == 2 and conversa["title"] == "Nova conversa":
            title = content[:57].strip()
            if len(content) > 57:
                title += "…"
            conn.execute("UPDATE conversations SET title = ? WHERE id = ?", (title or "Nova conversa", conversation_id))
        conn.execute(
            "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (conversation_id,),
        )
        user_row = conn.execute(
            "SELECT id, role, content, metadata_json, created_at FROM conversation_messages WHERE id = ?",
            (user_cursor.lastrowid,),
        ).fetchone()
        assistant_row = conn.execute(
            "SELECT id, role, content, metadata_json, created_at FROM conversation_messages WHERE id = ?",
            (assistant_cursor.lastrowid,),
        ).fetchone()

    return {
        "conversation_id": conversation_id,
        "user_message": _message_dict(user_row),
        "assistant_message": _message_dict(assistant_row),
        "recommendations": answer.get("recommendations", []),
        "rewatch_recommendations": answer.get("rewatch_recommendations", []),
        "personalization": answer.get("personalization", {}),
    }


@router.post("/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
def adicionar_mensagem_usuario(
    request: Request,
    conversation_id: int,
    data: ConversationMessageRequest,
    usuario: dict = Depends(get_current_user),
):
    """Armazena a mensagem do usuário. Respostas da IA serão gravadas pelo serviço interno."""
    content = data.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="A mensagem não pode estar vazia.")

    with get_connection() as conn:
        conversa = _owned_conversation(conn, conversation_id, usuario["id"])
        if conversa["status"] != "active":
            raise HTTPException(status_code=409, detail="Esta conversa já foi encerrada.")
        cursor = conn.execute(
            "INSERT INTO conversation_messages (conversation_id, role, content) VALUES (?, 'user', ?)",
            (conversation_id, content),
        )
        conn.execute(
            "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (conversation_id,),
        )
        row = conn.execute(
            "SELECT id, role, content, metadata_json, created_at FROM conversation_messages WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return _message_dict(row)


@router.delete("/{conversation_id}")
def excluir_conversa(
    conversation_id: int, usuario: dict = Depends(get_current_user)
):
    """Exclui permanentemente uma conversa pertencente ao usuário autenticado."""
    with get_connection() as conn:
        _owned_conversation(conn, conversation_id, usuario["id"])
        conn.execute(
            "DELETE FROM conversations WHERE id = ? AND user_id = ?",
            (conversation_id, usuario["id"]),
        )
    return {
        "id": conversation_id,
        "deleted": True,
        "message": "Conversa excluída com sucesso.",
    }


@router.post("/{conversation_id}/resume")
def retomar_conversa(
    conversation_id: int, usuario: dict = Depends(get_current_user)
):
    """Reabre uma conversa encerrada do próprio usuário, preservando mensagens e feedbacks."""
    with get_connection() as conn:
        _owned_conversation(conn, conversation_id, usuario["id"])
        conn.execute(
            "UPDATE conversations SET status = 'active', updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND user_id = ?",
            (conversation_id, usuario["id"]),
        )
        row = _owned_conversation(conn, conversation_id, usuario["id"])
    return {**dict(row), "message": "Conversa retomada com sucesso."}


@router.post("/{conversation_id}/close")
def encerrar_conversa(
    conversation_id: int, usuario: dict = Depends(get_current_user)
):
    with get_connection() as conn:
        _owned_conversation(conn, conversation_id, usuario["id"])
        conn.execute(
            "UPDATE conversations SET status = 'closed', updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND user_id = ?",
            (conversation_id, usuario["id"]),
        )
    return {"id": conversation_id, "status": "closed", "message": "Conversa encerrada."}
