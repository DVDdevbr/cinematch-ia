"""Sincroniza metadados e logotipos de provedores do TMDB.

Execute na pasta backend:
    python -m scripts.sincronizar_metadados_tmdb --force
"""
import argparse
import json

from app.routers.catalog import sync_catalog_metadata, get_cached_title_metadata

parser = argparse.ArgumentParser(description="Sincroniza metadados do TMDB para o CineMatch IA.")
parser.add_argument("--force", action="store_true", help="Atualiza todos os títulos, inclusive o cache existente.")
args = parser.parse_args()

result = sync_catalog_metadata(force=args.force)
with_logos = 0
provider_count = 0
for title_id in [f"film-{i:02d}" for i in range(1, 11)] + [f"series-{i:02d}" for i in range(1, 11)] + [f"anime-{i:02d}" for i in range(1, 11)]:
    metadata = get_cached_title_metadata(title_id) or {}
    providers = metadata.get("providers") or []
    provider_count += len(providers)
    if any(p.get("logo") or p.get("logo_path") for p in providers):
        with_logos += 1

result["titles_with_provider_logos"] = with_logos
result["providers_cached"] = provider_count
print(json.dumps(result, ensure_ascii=False, indent=2))
if result["errors"]:
    raise SystemExit(1)
if provider_count and with_logos == 0:
    raise SystemExit("O TMDB retornou provedores, mas nenhum logotipo. Verifique a resposta da API.")
