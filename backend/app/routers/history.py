import json

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_connection
from app.security import get_current_user

router = APIRouter(
    prefix="/api/recommendations/history",
    tags=["Histórico de recomendações"]
)


@router.get("")
def listar_historico(usuario: dict = Depends(get_current_user)):
    """Lista as últimas 50 recomendações do usuário autenticado."""
    with get_connection() as conn:
        registros = conn.execute(
            """
            SELECT id, prompt, result_json, created_at
            FROM recommendation_history
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 50
            """,
            (usuario["id"],)
        ).fetchall()

    historico = []
    for registro in registros:
        try:
            resultado = json.loads(registro["result_json"])
        except (TypeError, json.JSONDecodeError):
            resultado = {"message": "Não foi possível interpretar este resultado.", "recommendations": []}

        historico.append({
            "id": registro["id"],
            "prompt": registro["prompt"],
            "result": resultado,
            "created_at": registro["created_at"]
        })

    return {"total": len(historico), "items": historico}


@router.get("/{history_id}")
def consultar_recomendacao(
    history_id: int,
    usuario: dict = Depends(get_current_user)
):
    """Consulta uma recomendação específica, pertencente ao usuário autenticado."""
    with get_connection() as conn:
        registro = conn.execute(
            """
            SELECT id, prompt, result_json, created_at
            FROM recommendation_history
            WHERE id = ? AND user_id = ?
            """,
            (history_id, usuario["id"])
        ).fetchone()

    if registro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recomendação não encontrada no seu histórico."
        )

    try:
        resultado = json.loads(registro["result_json"])
    except (TypeError, json.JSONDecodeError):
        resultado = {"message": "Não foi possível interpretar este resultado.", "recommendations": []}

    return {
        "id": registro["id"],
        "prompt": registro["prompt"],
        "result": resultado,
        "created_at": registro["created_at"]
    }


@router.delete("/{history_id}")
def excluir_recomendacao(
    history_id: int,
    usuario: dict = Depends(get_current_user)
):
    """Exclui somente um registro pertencente ao usuário autenticado."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            DELETE FROM recommendation_history
            WHERE id = ? AND user_id = ?
            """,
            (history_id, usuario["id"])
        )

    if cursor.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recomendação não encontrada no seu histórico."
        )

    return {"message": "Recomendação removida do histórico."}
