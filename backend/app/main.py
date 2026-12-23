from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.limiter import limiter

from app.config import FRONTEND_ORIGINS
from app.database import init_db
from app.routers import auth, catalog, recommendations, favorites, ratings, history, watched, lists, conversations, feedback

app = FastAPI(
    title="CineMatch IA",
    version="0.1.0",
    description="API de recomendação de entretenimento."
)

# Configuração global do limitador e resposta padronizada HTTP 429.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


@app.get("/api/health", tags=["Sistema"])
def health():
    return {"status": "online", "project": "CineMatch IA"}


app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(recommendations.router)
app.include_router(favorites.router)
app.include_router(ratings.router)
app.include_router(history.router)

app.include_router(watched.router)
app.include_router(lists.router)

app.include_router(conversations.router)
app.include_router(feedback.router)
