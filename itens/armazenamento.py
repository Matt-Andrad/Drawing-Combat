"""Onde os desenhos ficam guardados: Supabase Storage em produção, media/ em desenvolvimento."""

import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage


def _usa_supabase():
    return bool(settings.SUPABASE_URL and settings.SUPABASE_SERVICE_KEY)


def _cabecalhos():
    chave = settings.SUPABASE_SERVICE_KEY
    cabecalhos = {"apikey": chave}
    if chave.startswith("eyJ"):  # chave service_role antiga (JWT)
        cabecalhos["Authorization"] = f"Bearer {chave}"
    return cabecalhos


def salvar(caminho, dados, tipo):
    if not _usa_supabase():
        return default_storage.save(caminho, ContentFile(dados))
    resposta = requests.post(
        f"{settings.SUPABASE_URL}/storage/v1/object/{settings.SUPABASE_BUCKET}/{caminho}",
        headers={**_cabecalhos(), "Content-Type": tipo, "x-upsert": "true"},
        data=dados,
        timeout=20,
    )
    resposta.raise_for_status()
    return caminho


def ler(caminho):
    if not _usa_supabase():
        with default_storage.open(caminho) as arquivo:
            return arquivo.read()
    resposta = requests.get(url_publica(caminho), timeout=20)
    resposta.raise_for_status()
    return resposta.content


def apagar(caminho):
    if not _usa_supabase():
        default_storage.delete(caminho)
        return
    requests.delete(
        f"{settings.SUPABASE_URL}/storage/v1/object/{settings.SUPABASE_BUCKET}/{caminho}",
        headers=_cabecalhos(),
        timeout=20,
    )


def url_publica(caminho):
    if not _usa_supabase():
        return default_storage.url(caminho)
    return (
        f"{settings.SUPABASE_URL}/storage/v1/object/public/{settings.SUPABASE_BUCKET}/{caminho}"
    )
