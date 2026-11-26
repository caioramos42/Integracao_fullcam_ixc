"""Utilitários compartilhados pelo fluxo de limpeza."""

import os
import re


def require_env(name: str) -> str:
    """Retorna uma variável de ambiente obrigatória."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} não definido")
    return value


def formatar_documento(raw: str) -> str | None:
    """Normaliza CPF/CNPJ para os formatos usados pelo IXC."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11:
        return f"{digits[0:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:11]}"
    if len(digits) == 14:
        return f"{digits[0:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:14]}"
    return None


def get_field(record, key):
    """Lê um campo de um dicionário ou objeto de registro."""
    return record[key] if isinstance(record, dict) else getattr(record, key)


def trow(error_value: str):
    """Levanta ValueError; mantido para compatibilidade com o fluxo existente."""
    raise ValueError(error_value)
