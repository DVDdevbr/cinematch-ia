from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_connection
from app.routers.catalog import load_catalog
from app.security import get_current_user

router = APIRouter(prefix="/api/watched", tags=["Já assisti"])


def _catalog_index() -> dict:
    return {str(item["id"]): item for item in load_catalog()}


@router.get("")
def listar_assistidos(usuario: dict = Depends(get_current_user)):
    """Lista os títulos marcados como assistidos pelo usuário autenticado."""
    with get_connection() as conn:
        registros = conn.execute(
            """
            SELECT title_id, created_at
            FROM watched_titles
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (usuario["id"],),
        ).fetchall()

    catalogo = _catalog_index()
    itens = [
        {**catalogo[registro["title_id"]], "watched_at": registro["created_at"]}
        for registro in registros
        if registro["title_id"] in catalogo
    ]
    return {"total": len(itens), "ids": [item["id"] for item in itens], "items": itens}


@router.post("/{title_id}", status_code=status.HTTP_201_CREATED)
def marcar_como_assistido(
    title_id: str, usuario: dict = Depends(get_current_user)
):
    """Marca um título do catálogo como assistido; chamadas repetidas são seguras."""
    if title_id not in _catalog_index():
        raise HTTPException(status_code=404, detail="Título não encontrado no catálogo.")

    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO watched_titles (user_id, title_id)
            VALUES (?, ?)
            """,
            (usuario["id"], title_id),
        )

    return {"message": "Título marcado como assistido.", "title_id": title_id, "watched": True}


@router.delete("/{title_id}")
def desmarcar_como_assistido(
    title_id: str, usuario: dict = Depends(get_current_user)
):
    """Remove a marcação de assistido pertencente ao usuário autenticado."""
    if title_id not in _catalog_index():
        raise HTTPException(status_code=404, detail="Título não encontrado no catálogo.")

    with get_connection() as conn:
        conn.execute(
            "DELETE FROM watched_titles WHERE user_id = ? AND title_id = ?",
            (usuario["id"], title_id),
        )

    return {"message": "Marcação de assistido removida.", "title_id": title_id, "watched": False}
