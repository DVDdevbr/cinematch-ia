from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_connection
from app.models import RatingRequest
from app.routers.catalog import load_catalog
from app.security import get_current_user

router = APIRouter(prefix="/api/ratings", tags=["Avaliações"])


def validar_titulo(title_id: str):
    titulo = next((item for item in load_catalog() if item["id"] == title_id), None)
    if titulo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Título não encontrado no catálogo."
        )
    return titulo


@router.get("/{title_id}")
def consultar_avaliacoes(title_id: str):
    """Consulta pública da média e das avaliações de um título."""
    validar_titulo(title_id)

    with get_connection() as conn:
        resumo = conn.execute(
            """
            SELECT ROUND(AVG(score), 1) AS media, COUNT(*) AS total
            FROM ratings
            WHERE title_id = ?
            """,
            (title_id,)
        ).fetchone()

        avaliacoes = conn.execute(
            """
            SELECT ratings.score, ratings.comment, ratings.created_at,
                   ratings.updated_at, users.name AS user_name
            FROM ratings
            JOIN users ON users.id = ratings.user_id
            WHERE ratings.title_id = ?
            ORDER BY ratings.updated_at DESC, ratings.id DESC
            """,
            (title_id,)
        ).fetchall()

    return {
        "title_id": title_id,
        "average": resumo["media"] or 0,
        "total": resumo["total"],
        "items": [dict(item) for item in avaliacoes]
    }


@router.get("/{title_id}/mine")
def consultar_minhas_avaliacoes(
    title_id: str,
    usuario: dict = Depends(get_current_user)
):
    """Retorna a avaliação do usuário autenticado para o título."""
    validar_titulo(title_id)

    with get_connection() as conn:
        avaliacao = conn.execute(
            """
            SELECT score, comment, created_at, updated_at
            FROM ratings
            WHERE user_id = ? AND title_id = ?
            """,
            (usuario["id"], title_id)
        ).fetchone()

    return dict(avaliacao) if avaliacao else None


@router.put("/{title_id}")
def salvar_avaliacao(
    title_id: str,
    dados: RatingRequest,
    usuario: dict = Depends(get_current_user)
):
    """Cria ou atualiza a avaliação do usuário para um título."""
    validar_titulo(title_id)
    comentario = dados.comment.strip() if dados.comment else None
    if comentario == "":
        comentario = None

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO ratings (user_id, title_id, score, comment)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, title_id) DO UPDATE SET
                score = excluded.score,
                comment = excluded.comment,
                updated_at = CURRENT_TIMESTAMP
            """,
            (usuario["id"], title_id, dados.score, comentario)
        )

        avaliacao = conn.execute(
            """
            SELECT score, comment, created_at, updated_at
            FROM ratings
            WHERE user_id = ? AND title_id = ?
            """,
            (usuario["id"], title_id)
        ).fetchone()

    return {
        "message": "Avaliação salva com sucesso.",
        "title_id": title_id,
        "rating": dict(avaliacao)
    }


@router.delete("/{title_id}")
def excluir_avaliacao(
    title_id: str,
    usuario: dict = Depends(get_current_user)
):
    """Exclui somente a avaliação pertencente ao usuário autenticado."""
    validar_titulo(title_id)

    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM ratings WHERE user_id = ? AND title_id = ?",
            (usuario["id"], title_id)
        )

    if cursor.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Você ainda não avaliou este título."
        )

    return {"message": "Sua avaliação foi removida.", "title_id": title_id}
