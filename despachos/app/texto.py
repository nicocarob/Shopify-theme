from __future__ import annotations

import re
import unicodedata


def fold(texto: str) -> str:
    """Minúsculas y sin tildes. El largo se mantiene en texto español normal."""
    salida = []
    for caracter in texto or "":
        base = "".join(
            c
            for c in unicodedata.normalize("NFD", caracter)
            if unicodedata.category(c) != "Mn"
        )
        salida.append(base.lower() if base else "")
    return "".join(salida)


def clave(texto: str) -> str:
    limpio = fold(texto).upper().replace("'", "").replace("’", "").replace("`", "")
    limpio = re.sub(r"[^A-Z0-9 ]", " ", limpio)
    return re.sub(r"\s+", " ", limpio).strip()


def colapsar(texto: str) -> str:
    return re.sub(r"\s+", " ", (texto or "").strip())


def solo_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto or "")


def region_despacho(texto: str) -> str:
    nombre = clave(texto)
    if not nombre:
        return ""
    if "METROPOLITANA" in nombre or nombre in {"SANTIAGO", "RM"}:
        return "METROPOLITANA"
    if "PARINACOTA" in nombre or "ARICA" in nombre:
        return "ARICA Y PARINACOTA"
    if "TARAPACA" in nombre:
        return "TARAPACA"
    if "ANTOFAGASTA" in nombre:
        return "ANTOFAGASTA"
    if "ATACAMA" in nombre:
        return "ATACAMA"
    if "COQUIMBO" in nombre:
        return "COQUIMBO"
    if "VALPARAISO" in nombre:
        return "VALPARAISO"
    if "OHIGGINS" in nombre or "O HIGGINS" in nombre:
        return "OHIGGINS"
    if "NUBLE" in nombre:
        return "NUBLE"
    if "BIOBIO" in nombre or "BIO BIO" in nombre:
        return "BIOBIO"
    if "ARAUCANIA" in nombre:
        return "ARAUCANIA"
    if "LOS RIOS" in nombre or nombre.endswith("RIOS"):
        return "LOS RIOS"
    if "LOS LAGOS" in nombre:
        return "LOS LAGOS"
    if "AYSEN" in nombre or "AISEN" in nombre:
        return "AYSEN"
    if "MAGALLANES" in nombre:
        return "MAGALLANES"
    if "MAULE" in nombre:
        return "MAULE"
    return nombre


def regiones_compatibles(shopify: str, catalogo: str) -> bool:
    if shopify == catalogo:
        return True
    if not shopify or not catalogo:
        return False
    return {shopify, catalogo} == {"NUBLE", "BIOBIO"}


def codigo_pais(texto: str) -> str:
    nombre = clave(texto)
    if nombre in {"CL", "CHILE"}:
        return "CL"
    if nombre in {"MX", "MEXICO", "MEX"}:
        return "MX"
    if nombre in {
        "US",
        "USA",
        "EEUU",
        "EE UU",
        "ESTADOS UNIDOS",
        "UNITED STATES",
        "UNITED STATES OF AMERICA",
    }:
        return "US"
    return "XX" if nombre else ""


def numero_pedido(nombre: str) -> int:
    numeros = re.findall(r"\d+", nombre or "")
    return int(numeros[-1]) if numeros else 0


def limpiar_rut(texto: str) -> str:
    return re.sub(r"[\s.\-]", "", (texto or "").upper())


def parece_rut(texto: str) -> bool:
    return re.fullmatch(r"\d{7,8}[0-9K]", texto or "") is not None
