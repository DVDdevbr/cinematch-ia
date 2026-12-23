"""Baixa pôsteres e imagens de fundo dos 30 títulos do CineMatch IA usando a API do TMDB.

Execute a partir da pasta backend com: python scripts\\sincronizar_posteres_tmdb.py
O token é lido de backend/.env e nunca é gravado no catálogo.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
CATALOG_PATH = BACKEND_DIR / "data" / "catalog.json"
FRONTEND_DIR = PROJECT_DIR / "frontend"
POSTERS_DIR = FRONTEND_DIR / "assets" / "posters"
BACKDROPS_DIR = FRONTEND_DIR / "assets" / "backdrops"
API_BASE = "https://api.themoviedb.org/3"
IMAGE_BASE = "https://image.tmdb.org/t/p"

# Consultas em inglês ajudam a diferenciar títulos com nomes localizados.
# O ano do catálogo também é usado para evitar selecionar uma obra homônima.
TMDB_ID_OVERRIDES = {
    # ID oficial do filme A Viagem de Chihiro (Spirited Away, 2001).
    "film-09": 129,
}

TMDB_QUERIES = {
    "film-01": "Inception",
    "film-02": "Interstellar",
    "film-03": "Parasite",
    "film-04": "Knives Out",
    "film-05": "The Truman Show",
    "film-06": "Whiplash",
    "film-07": "Get Out",
    "film-08": "Mad Max: Fury Road",
    "film-09": "Spirited Away",
    "film-10": "The Grand Budapest Hotel",
    "series-01": "Dark",
    "series-02": "Breaking Bad",
    "series-03": "Stranger Things",
    "series-04": "The Bear",
    "series-05": "Sherlock",
    "series-06": "Black Mirror",
    "series-07": "The Office",
    "series-08": "Arcane",
    "series-09": "The Last of Us",
    "series-10": "Chernobyl",
    "anime-01": "Death Note",
    "anime-02": "Attack on Titan",
    "anime-03": "Fullmetal Alchemist Brotherhood",
    "anime-04": "Steins Gate",
    "anime-05": "Jujutsu Kaisen",
    "anime-06": "Monster",
    "anime-07": "Haikyu",
    "anime-08": "Frieren Beyond Journeys End",
    "anime-09": "One Punch Man",
    "anime-10": "Erased",
}


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def requisicao_json(url: str, token: str) -> dict:
    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "CineMatchIA-StudentProject/1.0",
        },
    )
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def baixar_imagem(url: str, destino: Path, token: str | None = None) -> bool:
    headers = {"User-Agent": "CineMatchIA-StudentProject/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=45) as response:
            conteudo = response.read()
            content_type = response.headers.get("Content-Type", "")
        if not content_type.startswith("image/") or len(conteudo) < 2_000:
            print(f"  Imagem inválida ou muito pequena: {url}")
            return False
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return True
    except (HTTPError, URLError, TimeoutError) as erro:
        print(f"  Falha ao baixar imagem: {erro}")
        return False


def buscar_resultado(item: dict, consulta: str, token: str) -> dict | None:
    tipo = item["type"]
    endpoint = "movie" if tipo == "filme" else "tv"
    parametro_ano = "year" if endpoint == "movie" else "first_air_date_year"
    params = {
        "query": consulta,
        "language": "pt-BR",
        "include_adult": "false",
        parametro_ano: str(item["year"]),
        "page": "1",
    }
    url = f"{API_BASE}/search/{endpoint}?{urlencode(params)}"
    dados = requisicao_json(url, token)
    resultados = dados.get("results", [])

    # Se a busca localizada não retornar candidatos, tenta novamente em inglês.
    if not resultados:
        params["language"] = "en-US"
        url = f"{API_BASE}/search/{endpoint}?{urlencode(params)}"
        resultados = requisicao_json(url, token).get("results", [])

    if not resultados:
        return None

    consulta_norm = normalizar(consulta)
    candidatos = []
    for resultado in resultados:
        nome = resultado.get("title") or resultado.get("name") or ""
        original = resultado.get("original_title") or resultado.get("original_name") or ""
        data = resultado.get("release_date") or resultado.get("first_air_date") or ""
        try:
            ano = int(data[:4])
        except (TypeError, ValueError):
            ano = None
        similaridade = max(
            SequenceMatcher(None, consulta_norm, normalizar(nome)).ratio(),
            SequenceMatcher(None, consulta_norm, normalizar(original)).ratio(),
        )
        diferenca_ano = abs(ano - int(item["year"])) if ano else 99
        pontuacao = similaridade - min(diferenca_ano, 20) * 0.025
        if resultado.get("poster_path"):
            candidatos.append((pontuacao, resultado))

    if not candidatos:
        return None
    candidatos.sort(key=lambda par: (par[0], par[1].get("vote_count", 0)), reverse=True)
    melhor_pontuacao, melhor = candidatos[0]
    if melhor_pontuacao < 0.35:
        return None
    return melhor


def main() -> int:
    load_dotenv(BACKEND_DIR / ".env")
    token = os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()
    if not token:
        print("ERRO: TMDB_READ_ACCESS_TOKEN não foi encontrado em backend/.env")
        print("Adicione seu Read Access Token do TMDB ao .env. Não compartilhe esse token.")
        return 1

    if not CATALOG_PATH.exists():
        print(f"ERRO: catálogo não encontrado: {CATALOG_PATH}")
        return 1

    catalogo = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if len(catalogo) != 30:
        print(f"AVISO: o catálogo contém {len(catalogo)} títulos, não 30.")

    POSTERS_DIR.mkdir(parents=True, exist_ok=True)
    BACKDROPS_DIR.mkdir(parents=True, exist_ok=True)
    sucessos = 0
    falhas = []

    print(f"Iniciando sincronização de {len(catalogo)} títulos com o TMDB...\n")
    for indice, item in enumerate(catalogo, start=1):
        titulo_id = item["id"]
        consulta = TMDB_QUERIES.get(titulo_id, item["title"])
        print(f"[{indice:02}/{len(catalogo)}] {item['title']} ({item['year']})")
        try:
            tmdb_id_fixo = TMDB_ID_OVERRIDES.get(titulo_id)
            if tmdb_id_fixo:
                # Busca direta por ID evita falha de similaridade entre títulos
                # localizados em português e o título original japonês/inglês.
                endpoint_detalhe = "movie" if item["type"] == "filme" else "tv"
                url_detalhe = f"{API_BASE}/{endpoint_detalhe}/{tmdb_id_fixo}?language=pt-BR"
                resultado = requisicao_json(url_detalhe, token)
            else:
                resultado = buscar_resultado(item, consulta, token)
            if not resultado:
                falhas.append(item["title"])
                print("  Não foi possível identificar um pôster confiável.\n")
                continue

            poster_path = resultado.get("poster_path")
            poster_url = f"{IMAGE_BASE}/w500{poster_path}"
            poster_relativo = f"assets/posters/{titulo_id}.jpg"
            poster_destino = FRONTEND_DIR / poster_relativo
            if not baixar_imagem(poster_url, poster_destino):
                falhas.append(item["title"])
                print("  Pôster não foi salvo.\n")
                continue

            item["poster"] = poster_relativo
            backdrop_path = resultado.get("backdrop_path")
            if backdrop_path:
                backdrop_relativo = f"assets/backdrops/{titulo_id}.jpg"
                backdrop_url = f"{IMAGE_BASE}/w1280{backdrop_path}"
                if baixar_imagem(backdrop_url, FRONTEND_DIR / backdrop_relativo):
                    item["backdrop"] = backdrop_relativo
            item["tmdb_id"] = resultado.get("id")
            sucessos += 1
            nome_encontrado = resultado.get("title") or resultado.get("name") or consulta
            print(f"  OK: {nome_encontrado} | TMDB ID {resultado.get('id')}\n")
            time.sleep(0.15)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as erro:
            falhas.append(item["title"])
            print(f"  Erro: {erro}\n")

    CATALOG_PATH.write_text(
        json.dumps(catalogo, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("=" * 58)
    print(f"Pôsteres baixados: {sucessos}/{len(catalogo)}")
    print(f"Pasta dos pôsteres: {POSTERS_DIR}")
    print(f"Pasta dos fundos: {BACKDROPS_DIR}")
    print(f"Catálogo atualizado: {CATALOG_PATH}")
    if falhas:
        print("Títulos que precisam de revisão manual:")
        for titulo in falhas:
            print(f" - {titulo}")
    print("\nConfira visualmente os 30 arquivos antes de publicar.")
    return 0 if sucessos == len(catalogo) else 2


if __name__ == "__main__":
    sys.exit(main())
