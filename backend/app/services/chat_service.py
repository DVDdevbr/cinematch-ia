"""Motor de recomendações contextual e unificado do CineMatch IA."""

import json
import logging
import re
import unicodedata
from collections import Counter

from app.config import GEMINI_API_KEY, GEMINI_MODEL


def _norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", value.casefold()).strip()


def _metadata_for(title_id: str) -> dict:
    from app.routers.catalog import get_cached_title_metadata
    return get_cached_title_metadata(title_id) or {}


def _catalog_for_chat(catalog: list[dict]) -> list[dict]:
    """Monta catálogo compacto usando somente metadados confirmados."""
    items = []
    for item in catalog:
        metadata = _metadata_for(str(item.get("id")))
        items.append({
            "id": str(item["id"]),
            "title": item["title"],
            "type": item.get("type"),
            "year": item.get("year"),
            "genres": item.get("genres", []),
            "synopsis": item.get("synopsis", ""),
            "directors": metadata.get("directors", []),
            "cast": [person.get("name") for person in metadata.get("cast", []) if person.get("name")],
            "streaming_in_brazil": [
                {"name": provider.get("name"), "availability": provider.get("category")}
                for provider in metadata.get("providers", []) if provider.get("name")
            ],
        })
    return items


def _profile_from_signals(user_profile: dict, catalog: list[dict]) -> dict:
    """Combina favoritos, notas, feedback e interesses expressos anteriormente."""
    catalog_by_id = {str(item.get("id")): item for item in catalog}
    genres, actors, directors, platforms = Counter(), Counter(), Counter(), Counter()
    favorite_ids = {str(value) for value in user_profile.get("favorite_ids", [])}
    watched_ids = {str(value) for value in user_profile.get("watched_ids", [])}
    saved_ids = {str(value) for value in user_profile.get("saved_ids", [])}
    ratings = user_profile.get("ratings", [])
    feedback = user_profile.get("feedback", [])

    def apply_title_signal(title_id: str, weight: float, dimensions=("genre", "actor", "director", "platform")):
        title = catalog_by_id.get(str(title_id))
        if not title or weight == 0:
            return
        if "genre" in dimensions:
            for genre in title.get("genres", []) or []:
                genres[str(genre)] += weight
        metadata = _metadata_for(str(title_id))
        if "actor" in dimensions:
            for person in metadata.get("cast", []) or []:
                if person.get("name"):
                    actors[str(person["name"])] += weight
        if "director" in dimensions:
            for director in metadata.get("directors", []) or []:
                if director:
                    directors[str(director)] += weight
        if weight > 0 and "platform" in dimensions:
            for provider in metadata.get("providers", []) or []:
                if provider.get("name") and provider.get("category") in ("Assinatura", "Gratuito", "Com anúncios"):
                    platforms[str(provider["name"])] += weight * 0.35

    # Favoritos são sinais positivos moderados, não uma proibição permanente.
    for title_id in favorite_ids:
        apply_title_signal(title_id, 0.65)

    for rating in ratings:
        score = int(rating.get("score", 3))
        apply_title_signal(str(rating.get("title_id")), (score - 3) / 2)

    disliked_feedback_ids = set()
    already_seen_feedback_ids = set()
    for item in feedback:
        title_id = str(item.get("title_id", ""))
        value = item.get("value")
        reason = _norm(item.get("reason", ""))
        if value == "like":
            apply_title_signal(title_id, 1.0)
        elif value == "dislike":
            disliked_feedback_ids.add(title_id)
            if reason == _norm("Já assisti"):
                already_seen_feedback_ids.add(title_id)
            elif reason == _norm("Não gosto do gênero"):
                apply_title_signal(title_id, -1.2, dimensions=("genre",))
            elif reason == _norm("Outro"):
                # Feedback sem motivo específico exclui o título, mas não presume
                # que o usuário rejeite todo o gênero, elenco ou direção.
                pass
            else:
                apply_title_signal(title_id, -0.8, dimensions=("genre", "actor", "director"))

    def positives(counter: Counter, limit: int = 10):
        return [name for name, score in counter.most_common() if score > 0][:limit]

    def negatives(counter: Counter, limit: int = 10):
        return [name for name, score in sorted(counter.items(), key=lambda pair: pair[1]) if score < 0][:limit]

    recent_messages = [str(value)[:700] for value in user_profile.get("recent_user_messages", []) if str(value).strip()][:12]
    # Plataformas citadas pelo próprio usuário em conversas anteriores são sinais,
    # não prova de assinatura atual nem de disponibilidade de um título.
    platform_names = ("Netflix", "Prime Video", "Disney+", "Max", "Apple TV+", "Crunchyroll", "Paramount+")
    for message in recent_messages:
        for platform in platform_names:
            if _norm(platform) in _norm(message):
                platforms[platform] += 0.5

    return {
        "favorite_title_ids": sorted(favorite_ids),
        "watched_title_ids": sorted(watched_ids),
        "saved_title_ids": sorted(saved_ids),
        "negative_feedback_title_ids": sorted(disliked_feedback_ids),
        "already_seen_from_feedback_ids": sorted(already_seen_feedback_ids),
        "preferred_genres": positives(genres),
        "disliked_genres": negatives(genres),
        "preferred_actors": positives(actors),
        "disliked_actors": negatives(actors),
        "preferred_directors": positives(directors),
        "disliked_directors": negatives(directors),
        "platforms_mentioned_or_confirmed_in_profile": positives(platforms, 6),
        "recent_preferences_expressed_in_conversations": recent_messages,
        "ratings_count": len(ratings),
        "feedback_count": len(feedback),
    }


def _wants_rewatch(prompt: str) -> bool:
    text = _norm(prompt)
    terms = (
        "reassistir", "reassistir", "assistir novamente", "ver de novo", "rever",
        "meus favoritos", "meu favorito", "favoritos", "algo que eu gostei",
        "algo parecido com meus favoritos", "vale a pena rever",
    )
    return any(term in text for term in terms)


def _candidate_rewatch_titles(prompt: str, favorites: list[dict], catalog: list[dict], profile: dict) -> list[dict]:
    if not favorites or not _wants_rewatch(prompt):
        return []
    text = _norm(prompt)
    catalog_by_id = {str(item.get("id")): item for item in catalog}
    preferred_genres = profile.get("preferred_genres", [])
    blocked = set(profile.get("saved_title_ids", [])) | set(profile.get("negative_feedback_title_ids", []))
    ranked = []
    for favorite in favorites:
        title_id = str(favorite.get("id"))
        item = catalog_by_id.get(title_id)
        if not item or title_id in blocked:
            continue
        metadata = _metadata_for(title_id)
        genres = item.get("genres", []) or []
        genre_match = any(_norm(genre) in text for genre in genres) or any(genre in preferred_genres for genre in genres)
        cast = [person.get("name", "") for person in metadata.get("cast", [])]
        director_names = metadata.get("directors", [])
        named_match = any(_norm(name) in text for name in cast + director_names if name)
        ranked.append((int(genre_match) + 2 * int(named_match), {
            "id": title_id,
            "title": item.get("title"),
            "type": item.get("type"),
            "year": item.get("year"),
            "poster": item.get("poster"),
            "reason": "Está entre seus favoritos e pode ser uma boa opção para rever.",
        }))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in ranked[:2]]


def _candidate_prompt_matches(prompt: str, item: dict, profile: dict) -> int:
    text = _norm(prompt)
    genres = item.get("genres", []) or []
    metadata = _metadata_for(str(item.get("id")))
    names = [person.get("name", "") for person in metadata.get("cast", [])]
    names += metadata.get("directors", [])
    score = 0
    if any(_norm(genre) in text for genre in genres if genre):
        score += 3
    if any(_norm(name) in text for name in names if name):
        score += 3
    if any(genre in profile.get("preferred_genres", []) for genre in genres):
        score += 2
    if any(_norm(name) in " ".join(_norm(x) for x in names) for name in profile.get("preferred_actors", []) + profile.get("preferred_directors", [])):
        score += 2
    if any(genre in profile.get("disliked_genres", []) for genre in genres):
        score -= 3
    return score


def generate_chat_reply(
    message: str,
    history: list[dict],
    catalog: list[dict],
    user_profile: dict | None = None,
) -> dict:
    """Gera resposta contextual com sinais unificados e exclusões aplicadas no backend."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY não configurada. Verifique o arquivo backend/.env.")

    from google import genai

    user_profile = user_profile or {}
    compact_catalog = _catalog_for_chat(catalog)
    profile = _profile_from_signals(user_profile, catalog)
    favorite_ids = set(profile["favorite_title_ids"])
    excluded_ids = (
        set(profile["watched_title_ids"])
        | set(profile["saved_title_ids"])
        | set(profile["negative_feedback_title_ids"])
        | set(profile["already_seen_from_feedback_ids"])
        | favorite_ids
    )
    catalog_by_id = {str(item.get("id")): item for item in catalog}
    allowed_candidates = [
        item for item in compact_catalog if str(item["id"]) not in excluded_ids
    ]
    allowed_candidates.sort(
        key=lambda item: _candidate_prompt_matches(message, catalog_by_id[item["id"]], profile),
        reverse=True,
    )
    recent_history = history[-20:]
    conversation_context = []
    for item in recent_history:
        if item.get("role") not in ("user", "assistant"):
            continue
        entry = {"role": item.get("role"), "content": str(item.get("content", ""))[:4000]}
        metadata = item.get("metadata")
        if metadata and item.get("role") == "assistant":
            entry["previous_recommendations"] = metadata.get("recommendations", [])[:3]
        conversation_context.append(entry)

    rewatch_titles = _candidate_rewatch_titles(
        message, user_profile.get("favorites", []), catalog, profile
    )
    instruction = f"""Você é a assistente de recomendações do CineMatch IA. Converse em português brasileiro.
Use o pedido atual como prioridade, acima de preferências antigas. Combine-o com o perfil persistente e o histórico da conversa. Preferências de plataforma inferidas são secundárias a uma plataforma explicitamente pedida agora.
Considere sinais positivos (favoritos, notas altas e feedback Gostei) e negativos (notas baixas e feedback Não gostei).
Não recomende em recommendations títulos já assistidos, salvos na Lista, marcados com feedback negativo ou que estejam nos Favoritos.
Favoritos só podem aparecer na seção separada rewatch_recommendations fornecida pelo backend; nunca os misture às recomendações normais.
Não recomende títulos fora da lista de candidatos autorizados. Não invente elenco, direção, sinopse nem disponibilidade.
Só afirme disponibilidade em plataforma quando houver provedor confirmado no próprio título; aluguel e compra não são assinatura.
Se o usuário não pedir títulos, retorne recommendations vazio. Máximo 3 recomendações normais.
Responda de forma específica, explicando a compatibilidade sem alegar certezas que os dados não sustentem.
Retorne exclusivamente JSON válido: {{"message":"texto","recommendations":[{{"id":"ID_AUTORIZADO","reason":"motivo"}}]}}.

PERFIL UNIFICADO DO USUÁRIO:
{json.dumps(profile, ensure_ascii=False)}

CANDIDATOS AUTORIZADOS (todos os demais títulos estão proibidos nesta resposta):
{json.dumps(allowed_candidates, ensure_ascii=False)}

HISTÓRICO RECENTE DA CONVERSA:
{json.dumps(conversation_context, ensure_ascii=False)}

NOVA MENSAGEM:
{json.dumps(message, ensure_ascii=False)}
"""

    client = genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=instruction,
        config={"response_mime_type": "application/json"},
    )
    raw_text = getattr(response, "text", None) or ""
    try:
        payload = json.loads(raw_text)
    except (TypeError, json.JSONDecodeError):
        logging.warning("Gemini retornou conteúdo fora do JSON esperado no chat.")
        payload = {"message": raw_text.strip(), "recommendations": []}

    assistant_text = str(payload.get("message") or "Não consegui formular uma resposta. Pode reformular sua mensagem?").strip()
    seen = set()
    clean_recommendations = []
    raw_recommendations = payload.get("recommendations", [])
    if isinstance(raw_recommendations, list):
        for recommendation in raw_recommendations:
            if not isinstance(recommendation, dict):
                continue
            title_id = str(recommendation.get("id", ""))
            if title_id not in catalog_by_id or title_id in excluded_ids or title_id in seen:
                continue
            title = catalog_by_id[title_id]
            clean_recommendations.append({
                "id": title_id,
                "title": title.get("title", "Título do catálogo"),
                "type": title.get("type", "Título"),
                "year": title.get("year"),
                "poster": title.get("poster"),
                "reason": str(recommendation.get("reason") or "Combina com parte do seu pedido e do seu perfil.")[:400],
            })
            seen.add(title_id)
            if len(clean_recommendations) >= 3:
                break

    return {
        "message": assistant_text[:5000],
        "recommendations": clean_recommendations,
        "rewatch_recommendations": rewatch_titles,
        "personalization": {
            "watched_excluded": len(profile["watched_title_ids"]),
            "saved_excluded": len(profile["saved_title_ids"]),
            "favorites_separated": len(favorite_ids),
            "negative_feedback_excluded": len(profile["negative_feedback_title_ids"]),
            "ratings_considered": profile["ratings_count"],
            "feedback_considered": profile["feedback_count"],
        },
    }
