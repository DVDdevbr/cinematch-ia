from fastapi import APIRouter, Depends, HTTPException, Request
from app.limiter import limiter

from app.database import get_connection
from app.models import RegisterRequest, LoginRequest
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])

@router.post("/register", status_code=201)
@limiter.limit("5/hour")
def register(request: Request, data: RegisterRequest):
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (data.name.strip(), data.email.lower(), hash_password(data.password))
            )
            user_id = cursor.lastrowid
        return {"access_token": create_access_token(user_id), "token_type": "bearer"}
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise HTTPException(status_code=409, detail="Este e-mail já está cadastrado.")
        raise

@router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, data: LoginRequest):
    with get_connection() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (data.email.lower(),)).fetchone()
    if not user or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")
    return {"access_token": create_access_token(user["id"]), "token_type": "bearer"}

@router.get("/me")
def me(usuario: dict = Depends(get_current_user)):
    """Retorna os dados da conta associada ao token enviado."""
    return usuario
