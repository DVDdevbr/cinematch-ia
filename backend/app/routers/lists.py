from fastapi import APIRouter, Depends, HTTPException, status

from app.database import get_connection
from app.routers.catalog import load_catalog
from app.security import get_current_user

router = APIRouter(prefix="/api/lists", tags=["Listas"])


def _catalog_index() -> dict:
    return {str(item["id"]): item for item in load_catalog()}


@router.get("")
def listar_titulos_salvos(usuario: dict = Depends(get_current_user)):
    """Retorna os títulos salvos na lista pessoal do usuário autenticado."""
    with get_connection() as conn:
        registros = conn.execute(
            """
            SELECT title_id, created_at
            FROM saved_titles
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (usuario["id"],),
        ).fetchall()

    catalogo = _catalog_index()
    itens = [
        {**catalogo[registro["title_id"]], "saved_at": registro["created_at"]}
        for registro in registros
        if registro["title_id"] in catalogo
    ]
    return {
        "total": len(itens),
        "ids": [item["id"] for item in itens],
        "items": itens,
    }


@router.post("/{title_id}", status_code=status.HTTP_201_CREATED)
def salvar_titulo(title_id: str, usuario: dict = Depends(get_current_user)):
    """Adiciona um título à lista pessoal; chamadas repetidas não duplicam."""
    if title_id not in _catalog_index():
        raise HTTPException(status_code=404, detail="Título não encontrado no catálogo.")

    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO saved_titles (user_id, title_id)
            VALUES (?, ?)
            """,
            (usuario["id"], title_id),
        )

    return {"message": "Título salvo na sua lista.", "title_id": title_id, "saved": True}


@router.delete("/{title_id}")
def remover_titulo_salvo(title_id: str, usuario: dict = Depends(get_current_user)):
    """Remove somente o título salvo pelo usuário autenticado."""
    if title_id not in _catalog_index():
        raise HTTPException(status_code=404, detail="Título não encontrado no catálogo.")

    with get_connection() as conn:
        conn.execute(
            "DELETE FROM saved_titles WHERE user_id = ? AND title_id = ?",
            (usuario["id"], title_id),
        )

    return {"message": "Título removido da sua lista.", "title_id": title_id, "saved": False}
