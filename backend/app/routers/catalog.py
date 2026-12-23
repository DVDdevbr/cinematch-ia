import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, HTTPException

from app.config import TMDB_READ_ACCESS_TOKEN

router = APIRouter(prefix="/api/catalog", tags=["Catálogo"])
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
CATALOG_PATH = DATA_DIR / "catalog.json"
METADATA_CACHE_PATH = DATA_DIR / "tmdb_metadata_cache.json"
TMDB_BASE = "https://api.themoviedb.org/3"
_METADATA_CACHE: dict[str, dict] = {}


def load_catalog():
    with CATALOG_PATH.open(encoding="utf-8") as file:
        return json.load(file)


def _load_metadata_cache() -> dict[str, dict]:
    try:
        with METADATA_CACHE_PATH.open(encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


_METADATA_CACHE.update(_load_metadata_cache())


def _save_metadata_cache() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary_path = METADATA_CACHE_PATH.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(_METADATA_CACHE, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_path.replace(METADATA_CACHE_PATH)


def _tmdb_json(url: str) -> dict:
    request = Request(url, headers={
        "Authorization": f"Bearer {TMDB_READ_ACCESS_TOKEN}",
        "Accept": "application/json",
        "User-Agent": "CineMatchIA/1.0",
    })
    with urlopen(request, timeout=12) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_title_metadata(item: dict, *, force: bool = False) -> dict:
    """Obtém créditos e provedores BR em chamadas independentes e normaliza os logos."""
    title_id = str(item.get("id", ""))
    if not title_id:
        raise ValueError("Título sem identificador.")
    if not force and title_id in _METADATA_CACHE:
        cached = _METADATA_CACHE[title_id]
        # Cache antigo sem logos precisa ser atualizado.
        providers = cached.get("providers") or []
        if providers and all(p.get("logo") or p.get("logo_path") for p in providers):
            return cached
    if not TMDB_READ_ACCESS_TOKEN:
        raise RuntimeError("TMDB_READ_ACCESS_TOKEN não está configurado.")

    media_type = "movie" if item.get("type") == "filme" else "tv"
    tmdb_id = item.get("tmdb_id")
    if not tmdb_id:
        raise ValueError(f"Identificador TMDB ausente para {title_id}.")

    # Créditos e provedores são consultados separadamente para evitar falhas
    # de expansão de sub-recurso em append_to_response.
    details = _tmdb_json(
        f"{TMDB_BASE}/{media_type}/{tmdb_id}?language=pt-BR&append_to_response=credits"
    )
    credits = details.get("credits") or {}
    directors = []
    for person in credits.get("crew") or []:
        job = person.get("job", "")
        if job == "Director" or (media_type == "tv" and job == "Series Director"):
            name = person.get("name")
            if name and name not in directors:
                directors.append(name)
    if media_type == "tv" and not directors:
        directors = [p.get("name") for p in details.get("created_by", []) if p.get("name")]

    cast = []
    for person in (credits.get("cast") or [])[:10]:
        if person.get("name"):
            cast.append({"name": person["name"], "character": person.get("character") or ""})

    provider_response = _tmdb_json(f"{TMDB_BASE}/{media_type}/{tmdb_id}/watch/providers")
    provider_data = ((provider_response.get("results") or {}).get("BR") or {})
    providers = []
    groups = [
        ("Assinatura", "flatrate"), ("Gratuito", "free"),
        ("Com anúncios", "ads"), ("Aluguel", "rent"), ("Compra", "buy"),
    ]
    seen = set()
    for label, key in groups:
        for provider in provider_data.get(key) or []:
            provider_id = provider.get("provider_id")
            if provider_id in seen:
                continue
            seen.add(provider_id)
            logo_path = provider.get("logo_path") or ""
            providers.append({
                "name": provider.get("provider_name", "Streaming"),
                "category": label,
                "logo": logo_path,
                "logo_path": logo_path,
                "provider_id": provider_id,
            })

    metadata = {
        "directors": directors[:5],
        "cast": cast,
        "providers": providers,
        "watch_link": provider_data.get("link"),
        "region": "BR",
        "source": "TMDB / JustWatch",
    }
    _METADATA_CACHE[title_id] = metadata
    _save_metadata_cache()
    return metadata


def get_cached_title_metadata(title_id: str) -> dict | None:
    return _METADATA_CACHE.get(str(title_id))


def sync_catalog_metadata(*, force: bool = False, delay_seconds: float = 0.25) -> dict:
    """Sincroniza os metadados dos títulos; pensado para execução manual via script."""
    import time

    if not TMDB_READ_ACCESS_TOKEN:
        raise RuntimeError("Configure TMDB_READ_ACCESS_TOKEN no arquivo backend/.env.")

    success, errors = [], []
    for item in load_catalog():
        title_id = str(item.get("id"))
        if not force and title_id in _METADATA_CACHE:
            success.append(title_id)
            continue
        try:
            fetch_title_metadata(item, force=force)
            success.append(title_id)
            time.sleep(max(0.0, delay_seconds))
        except (HTTPError, URLError, TimeoutError, ValueError, RuntimeError, json.JSONDecodeError) as error:
            errors.append({"id": title_id, "error": type(error).__name__})
    return {"total": len(load_catalog()), "cached": len(success), "errors": errors}


@router.get("")
def list_catalog(type: str | None = None, q: str | None = None):
    items = load_catalog()
    if type:
        items = [item for item in items if item["type"] == type]
    if q:
        term = q.casefold()
        items = [item for item in items if term in item["title"].casefold() or any(term in g.casefold() for g in item["genres"])]
    return {"total": len(items), "items": items}


@router.get("/{title_id}/metadata")
def get_title_metadata(title_id: str):
    item = next((x for x in load_catalog() if x["id"] == title_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Título não encontrado.")

    try:
        return fetch_title_metadata(item)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except HTTPError as error:
        raise HTTPException(status_code=502, detail="O TMDB não conseguiu fornecer os dados deste título.") from error
    except (URLError, TimeoutError, json.JSONDecodeError):
        raise HTTPException(status_code=502, detail="Não foi possível consultar os dados adicionais no TMDB.")
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/{title_id}")
def get_title(title_id: str):
    item = next((x for x in load_catalog() if x["id"] == title_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Título não encontrado.")
    return item
