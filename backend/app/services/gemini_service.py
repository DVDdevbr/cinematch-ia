import json
import re
import unicodedata
from collections import Counter

from google import genai

from app.config import GEMINI_API_KEY, GEMINI_MODEL
from app.routers.catalog import get_cached_title_metadata


def _norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", value.casefold()).strip()


def _contains_any(text: str, values: list[str]) -> bool:
    normalized = _norm(text)
    return any(_norm(value) and _norm(value) in normalized for value in values)


def _catalog_context(catalog: list[dict]) -> list[dict]:
    compact = []
    for item in catalog:
        metadata = get_cached_title_metadata(item.get("id")) or {}
        cast = metadata.get("cast") or []
        providers = metadata.get("providers") or []
        compact.append({
            "id": item["id"], "title": item["title"], "type": item["type"],
            "year": item.get("year"), "genres": item.get("genres", []),
            "synopsis": item.get("synopsis", ""),
            "directors_confirmed_by_tmdb": metadata.get("directors", []),
            "cast_confirmed_by_tmdb": [person.get("name") for person in cast if person.get("name")],
            "streaming_providers_in_brazil": [
                {"name": provider.get("name"), "availability": provider.get("category")}
                for provider in providers if provider.get("name")
            ],
            "metadata_available": bool(metadata),
        })
    return compact


def _favorite_profile(favorites: list[dict], ratings: list[dict], catalog: list[dict]) -> dict:
    """Extrai sinais positivos e negativos de favoritos e de todas as avaliações."""
    favorite_ids = {str(item.get("id")) for item in favorites}
    catalog_by_id = {str(item.get("id")): item for item in catalog}
    rating_by_id = {str(item.get("title_id")): int(item.get("score", 0)) for item in ratings}

    genre_weights, actor_weights, director_weights = Counter(), Counter(), Counter()
    liked_titles, rated_titles = [], []

    # Favoritos são um sinal positivo moderado; avaliações ajustam a intensidade.
    for item in favorites:
        title_id = str(item.get("id"))
        rating = rating_by_id.get(title_id)
        weight = 0.75 if rating is None else max(-1.0, min(1.0, (rating - 3) / 2))
        if weight == 0:
            weight = 0.25
        metadata = get_cached_title_metadata(title_id) or {}
        for genre in item.get("genres", []):
            genre_weights[str(genre)] += weight
        for person in metadata.get("cast", []):
            if person.get("name"):
                actor_weights[person["name"]] += weight
        for director in metadata.get("directors", []):
            director_weights[director] += weight
        liked_titles.append(item.get("title"))

    # Avaliações influenciam mesmo quando o título NÃO está nos favoritos.
    for title_id, score in rating_by_id.items():
        item = catalog_by_id.get(title_id)
        if not item:
            continue
        rated_titles.append({"title": item.get("title"), "score": score})
        if title_id in favorite_ids:
            # O peso da avaliação já foi aplicado no processamento dos favoritos.
            continue
        weight = (score - 3) / 2  # 5 estrelas = +1; 1 estrela = -1; 3 = neutro.
        if weight == 0:
            continue
        metadata = get_cached_title_metadata(title_id) or {}
        for genre in item.get("genres", []):
            genre_weights[str(genre)] += weight
        for person in metadata.get("cast", []):
            if person.get("name"):
                actor_weights[person["name"]] += weight
        for director in metadata.get("directors", []):
            director_weights[director] += weight

    def split_preferences(counter: Counter) -> tuple[list[str], list[str]]:
        liked = [name for name, value in counter.most_common() if value > 0][:8]
        disliked = [name for name, value in sorted(counter.items(), key=lambda pair: pair[1]) if value < 0][:8]
        return liked, disliked

    liked_genres, disliked_genres = split_preferences(genre_weights)
    liked_actors, disliked_actors = split_preferences(actor_weights)
    liked_directors, disliked_directors = split_preferences(director_weights)
    return {
        "favorite_title_ids": sorted(favorite_ids),
        "favorite_titles": liked_titles,
        "rated_titles": rated_titles,
        "preferred_genres": liked_genres,
        "disliked_genres": disliked_genres,
        "frequent_actors": liked_actors,
        "disliked_actors": disliked_actors,
        "frequent_directors": liked_directors,
        "disliked_directors": disliked_directors,
        "ratings_used": len(rating_by_id),
    }


def _requested_type(prompt: str) -> str | None:
    """Identifica uma restrição explícita de formato solicitada pelo usuário."""
    text = _norm(prompt)
    film_terms = ("filme", "filmes", "longametragem", "longas")
    series_terms = ("serie", "series", "seriado", "seriados")
    anime_terms = ("anime", "animes")
    found = []
    if any(term in text for term in film_terms):
        found.append("filme")
    if any(term in text for term in series_terms):
        found.append("série")
    if any(term in text for term in anime_terms):
        found.append("anime")
    return found[0] if len(found) == 1 else None


def _narrative_match(prompt: str, synopsis: str) -> bool:
    """Relaciona intenções narrativas a evidências textuais da sinopse."""
    text = _norm(prompt)
    summary = _norm(synopsis)
    concepts = {
        "reviravolta": ("reviravolta", "segredo", "revel", "desconfi", "consequencia inesperada", "destinos conectados"),
        "mistério": ("misterio", "investiga", "segredo", "desaparecimento", "detetive", "investigador"),
        "suspense": ("suspense", "ameaca", "perigo", "tragedia", "consequencia", "decisoes extremas"),
        "viagem no tempo": ("tempo", "epocas", "passado", "mensagens no tempo", "retorna ao passado"),
        "trama complexa": ("complex", "conexoes", "diferentes epocas", "consequencias", "destinos conectados"),
    }
    requested = [key for key in concepts if key in text]
    return any(any(_norm(term) in summary for term in concepts[key]) for key in requested)


def _score_candidates(prompt: str, catalog: list[dict], profile: dict) -> list[dict]:
    """Pontuação transparente: gêneros 30, atores 20, direção 20, streaming 20, narrativa 10."""
    genre_terms = [g for item in catalog for g in item.get("genres", []) if _contains_any(prompt, [g])]
    # Os nomes do elenco/direção vêm dos metadados confirmados, nunca de inferência da IA.
    all_metadata = {item["id"]: (get_cached_title_metadata(item.get("id")) or {}) for item in catalog}
    known_actors = {p.get("name") for meta in all_metadata.values() for p in meta.get("cast", []) if p.get("name")}
    known_directors = {d for meta in all_metadata.values() for d in meta.get("directors", []) if d}
    requested_actors = [name for name in known_actors if _contains_any(prompt, [name])]
    requested_directors = [name for name in known_directors if _contains_any(prompt, [name])]
    requested_streaming = [name for name in {p.get("name") for meta in all_metadata.values() for p in meta.get("providers", []) if p.get("name")} if _contains_any(prompt, [name])]
    requested_genres = list(dict.fromkeys(genre_terms + profile.get("preferred_genres", [])))
    requested_type = _requested_type(prompt)
    ranked = []
    for item in catalog:
        metadata = all_metadata[item["id"]]
        genres = item.get("genres", [])
        cast = [p.get("name") for p in metadata.get("cast", []) if p.get("name")]
        directors = metadata.get("directors", [])
        providers = metadata.get("providers", [])
        genre_match = bool(requested_genres) and any(_contains_any(" ".join(genres), [g]) for g in requested_genres)
        actor_match = any(_contains_any(" ".join(cast), [a]) for a in requested_actors + profile.get("frequent_actors", []))
        director_match = any(_contains_any(" ".join(directors), [d]) for d in requested_directors + profile.get("frequent_directors", []))
        stream_match = any(_norm(p.get("name")) in _norm(" ".join(requested_streaming)) and p.get("category") in ("Assinatura", "Gratuito", "Com anúncios") for p in providers)
        narrative_match = _narrative_match(prompt, item.get("synopsis", ""))
        disliked_genre_match = any(_contains_any(" ".join(genres), [g]) for g in profile.get("disliked_genres", []))
        disliked_actor_match = any(_contains_any(" ".join(cast), [a]) for a in profile.get("disliked_actors", []))
        disliked_director_match = any(_contains_any(" ".join(directors), [d]) for d in profile.get("disliked_directors", []))
        positive_score = (30 if genre_match else 0) + (20 if actor_match else 0) + (20 if director_match else 0) + (20 if stream_match else 0) + (10 if narrative_match else 0)
        preference_penalty = (10 if disliked_genre_match else 0) + (5 if disliked_actor_match else 0) + (5 if disliked_director_match else 0)
        score = max(0, min(100, positive_score - preference_penalty))
        type_match = requested_type is None or _norm(item.get("type")) == _norm(requested_type)
        ranked.append({"id": item["id"], "score": score, "matches": {"genres": genre_match, "actors": actor_match, "directors": director_match, "streaming_subscription_or_free": stream_match, "narrative": narrative_match, "disliked_preferences": bool(preference_penalty), "requested_type": type_match}, "metadata_available": bool(metadata), "type_match": type_match})
    return sorted(ranked, key=lambda item: item["score"], reverse=True)


def recommend_titles(prompt: str, catalog: list[dict], favorites: list[dict] | None = None, ratings: list[dict] | None = None) -> dict:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY não configurada. Crie o arquivo .env e adicione sua chave.")

    favorites = favorites or []
    ratings = ratings or []
    client = genai.Client(api_key=GEMINI_API_KEY)
    compact_catalog = _catalog_context(catalog)
    profile = _favorite_profile(favorites, ratings, catalog)
    ranking = _score_candidates(prompt, catalog, profile)
    rank_by_id = {entry["id"]: entry for entry in ranking}
    favorite_ids = set(profile["favorite_title_ids"])
    # Não repetir como recomendação um título que o usuário já salvou.
    candidates = [item for item in compact_catalog if item["id"] not in favorite_ids]
    requested_type = _requested_type(prompt)
    if requested_type:
        candidates = [item for item in candidates if _norm(item.get("type")) == _norm(requested_type)]
    candidates.sort(key=lambda item: rank_by_id[item["id"]]["score"], reverse=True)

    instruction = f"""Você é o recomendador do CineMatch IA. Recomende somente IDs presentes no catálogo.
Use o perfil derivado dos favoritos e de TODAS as avaliações como sinal adicional de preferência, sem
ignorar o pedido atual. Preferências negativas devem reduzir a prioridade de títulos semelhantes. Não recomende títulos que já estejam nos favoritos.
Nunca invente elenco, direção ou disponibilidade. Use apenas os metadados confirmados. Só mencione uma plataforma quando ela constar nos provedores confirmados do próprio título e na categoria permitida.
Streaming só é correspondência quando a categoria for Assinatura, Gratuito ou Com anúncios;
Aluguel e Compra não contam como assinatura. Se não houver dado confirmado, não afirme disponibilidade.
As pontuações e correspondências abaixo são calculadas pelo backend; não as altere.
Retorne JSON: {{"message":"...","recommendations":[{{"id":"ID_EXISTENTE","reason":"justificativa factual e específica"}}]}}.
Máximo 5, sem duplicatas, sem markdown.

PERFIL DERIVADO DOS FAVORITOS E AVALIAÇÕES:
{json.dumps(profile, ensure_ascii=False)}

PONTUAÇÃO OBJETIVA DO BACKEND (gêneros 30, atores 20, direção 20, streaming 20, narrativa 10):
{json.dumps(ranking, ensure_ascii=False)}

CATÁLOGO E METADADOS TMDB/JustWatch:
{json.dumps(candidates, ensure_ascii=False)}

PEDIDO ATUAL:
{prompt}
"""
    response = client.models.generate_content(model=GEMINI_MODEL, contents=instruction, config={"response_mime_type": "application/json"})
    data = json.loads(response.text)
    allowed = {
        item["id"]: item for item in catalog
        if item["id"] not in favorite_ids
        and (requested_type is None or _norm(item.get("type")) == _norm(requested_type))
    }
    clean, seen = [], set()
    for rec in data.get("recommendations", []):
        if not isinstance(rec, dict):
            continue
        title_id = rec.get("id")
        if title_id in allowed and title_id not in seen:
            score_data = rank_by_id[title_id]
            reason = str(rec.get("reason", "")).strip()
            if not score_data["matches"]["streaming_subscription_or_free"]:
                # Remove frases de disponibilidade não sustentadas pelos dados do TMDB/JustWatch.
                sentences = re.split(r"(?<=[.!?])\s+", reason)
                blocked = ("disponivel", "netflix", "prime video", "hbo max", "streaming", "plataforma", "assistir")
                sentences = [sentence for sentence in sentences if not any(term in _norm(sentence) for term in blocked)]
                reason = " ".join(sentences).strip()
            if not reason:
                reason = "Combina com parte das preferências identificadas no seu pedido e no seu perfil."
            clean.append({"id": title_id, "reason": reason[:400], "title": allowed[title_id]["title"], "type": allowed[title_id]["type"], "compatibility_score": score_data["score"], "matches": score_data["matches"]})
            seen.add(title_id)
        if len(clean) >= 5:
            break
    clean.sort(key=lambda item: item["compatibility_score"], reverse=True)
    # A mensagem global não pode prometer streaming para toda a lista se algum
    # título não tiver correspondência individual confirmada.
    all_streaming_confirmed = bool(clean) and all(
        item["matches"]["streaming_subscription_or_free"] for item in clean
    )
    if requested_type:
        type_label = {"filme": "filmes", "série": "séries", "anime": "animes"}[requested_type]
        message = f"Encontrei {len(clean)} {type_label} do catálogo alinhados ao seu pedido e ao seu perfil."
    elif all_streaming_confirmed:
        message = "Estas sugestões possuem disponibilidade confirmada em pelo menos uma das plataformas solicitadas."
    else:
        message = "Estas sugestões combinam com suas preferências. A disponibilidade em streaming é informada somente quando está confirmada para cada título."
    return {"message": message, "recommendations": clean, "personalization": {"favorites_considered": len(favorites), "ratings_considered": len(ratings), "ratings_used_in_profile": len(profile["rated_titles"]), "already_favorited_excluded": len(favorite_ids), "requested_type": requested_type}}
