import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

# A chave JWT nunca deve ter um valor padrão conhecido. O backend falha
# imediatamente se a variável não estiver configurada ou for fraca.
SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
if len(SECRET_KEY) < 32:
    raise RuntimeError(
        "SECRET_KEY ausente ou muito curta. Configure uma chave aleatória "
        "com pelo menos 32 caracteres no arquivo .env ou nas variáveis do ambiente."
    )

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./cinematch.db").strip()

# Aceita uma origem ou uma lista separada por vírgulas, útil para ambientes
# com frontend local e frontend publicado.
FRONTEND_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("FRONTEND_ORIGIN", "http://127.0.0.1:5500").split(",")
    if origin.strip()
]

# Compatibilidade com módulos que ainda importem o nome singular.
FRONTEND_ORIGIN = FRONTEND_ORIGINS[0] if FRONTEND_ORIGINS else ""

# Tokens externos permanecem exclusivamente no backend/.env.
TMDB_READ_ACCESS_TOKEN = os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()
