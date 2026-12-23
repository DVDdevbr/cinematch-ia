import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from app.limiter import limiter

from app.database import get_connection
from app.models import RecommendationRequest
from app.routers.catalog import load_catalog
from app.security import get_current_user
from app.services.gemini_service import recommend_titles

router = APIRouter(prefix="/api/recommendations", tags=["Recomendações"])


def _load_user_preferences(user_id: int, catalog: list[dict]) -> tuple[list[dict], list[dict]]:
    catalog_by_id = {item["id"]: item for item in catalog}
    with get_connection() as conn:
        favorite_rows = conn.execute(
            "SELECT title_id FROM favorites WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        rating_rows = conn.execute(
            "SELECT title_id, score FROM ratings WHERE user_id = ?",
            (user_id,),
        ).fetchall()
    favorites = [catalog_by_id[row["title_id"]] for row in favorite_rows if row["title_id"] in catalog_by_id]
    ratings = [dict(row) for row in rating_rows]
    return favorites, ratings


@router.post("/preview")
@limiter.limit("10/minute")
def preview(request: Request, data: RecommendationRequest, usuario: dict = Depends(get_current_user)):
    """Gera recomendações personalizadas com favoritos e avaliações do usuário autenticado."""
    try:
        catalog = load_catalog()
        favorites, ratings = _load_user_preferences(usuario["id"], catalog)
        resultado = recommend_titles(data.prompt, catalog, favorites=favorites, ratings=ratings)
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO recommendation_history (user_id, prompt, result_json) VALUES (?, ?, ?)",
                (usuario["id"], data.prompt.strip(), json.dumps(resultado, ensure_ascii=False)),
            )
            historico_id = cursor.lastrowid
        return {**resultado, "history_id": historico_id}
    except RuntimeError as exc:
        logging.exception("Erro de configuração da IA")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        logging.exception("Erro ao gerar ou salvar recomendação")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Erro ao processar a recomendação: {type(exc).__name__}")
