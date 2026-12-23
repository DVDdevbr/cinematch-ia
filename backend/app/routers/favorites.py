import json
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.config import SECRET_KEY
from app.database import get_connection
from app.routers.catalog import load_catalog
from app.security import ALGORITHM

router = APIRouter(prefix="/api/favorites", tags=["Favoritos"])
bearer_scheme = HTTPBearer(auto_error=False)


def obter_usuario_atual(
    credenciais: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)
):
    if credenciais is None:
        raise HTTPException(status_code=401, detail="Faça login para acessar seus favoritos.")

    try:
        dados = jwt.decode(credenciais.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        usuario_id = int(dados["sub"])
    except (JWTError, KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Sessão inválida ou expirada.")

    with get_connection() as conn:
        usuario = conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?", (usuario_id,)
        ).fetchone()

    if usuario is None:
        raise HTTPException(status_code=401, detail="Usuário não encontrado.")

    return dict(usuario)


@router.get("")
def listar_favoritos(usuario: dict = Depends(obter_usuario_atual)):
    with get_connection() as conn:
        registros = conn.execute(
            """
            SELECT title_id, created_at
            FROM favorites
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (usuario["id"],)
        ).fetchall()

    catalogo = {item["id"]: item for item in load_catalog()}
    itens = []
    for registro in registros:
        titulo = catalogo.get(registro["title_id"])
        if titulo:
            itens.append({**titulo, "favorited_at": registro["created_at"]})

    return {"total": len(itens), "items": itens}


@router.post("/{title_id}", status_code=status.HTTP_201_CREATED)
def adicionar_favorito(title_id: str, usuario: dict = Depends(obter_usuario_atual)):
    catalogo = load_catalog()
    titulo = next((item for item in catalogo if item["id"] == title_id), None)
    if titulo is None:
        raise HTTPException(status_code=404, detail="Título não encontrado no catálogo.")

    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO favorites (user_id, title_id)
            VALUES (?, ?)
            """,
            (usuario["id"], title_id)
        )

    return {"message": "Título adicionado aos favoritos.", "title_id": title_id}


@router.delete("/{title_id}", status_code=status.HTTP_200_OK)
def remover_favorito(title_id: str, usuario: dict = Depends(obter_usuario_atual)):
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM favorites WHERE user_id = ? AND title_id = ?",
            (usuario["id"], title_id)
        )

    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Este título não está nos seus favoritos.")

    return {"message": "Título removido dos favoritos.", "title_id": title_id}
