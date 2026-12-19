from __future__ import annotations

import csv
import io
import re
from collections import Counter

from app.estampado import parsear_propiedades
from app.modelos import Direccion, Linea
from app.texto import fold

CAMPOS = {
    "name": "pedido",
    "email": "email",
    "phone": "phone",
    "notes": "note",
    "note": "note",
    "note attributes": "note_attributes",
    "risk level": "risk",
    "cancelled at": "cancelled",
    "canceled at": "cancelled",
    "lineitem quantity": "qty",
    "lineitem name": "producto",
    "lineitem image": "imagen",
    "lineitem properties": "props",
    "lineitem property": "props",
    "billing name": "bill_name",
    "billing address1": "bill_address1",
    "billing address2": "bill_address2",
    "billing company": "bill_company",
    "billing city": "bill_city",
    "billing zip": "bill_zip",
    "billing province name": "bill_province",
    "billing province": "bill_province_fb",
    "billing country": "bill_country",
    "billing phone": "bill_phone",
    "shipping name": "ship_name",
    "shipping address1": "ship_address1",
    "shipping address2": "ship_address2",
    "shipping company": "ship_company",
    "shipping city": "ship_city",
    "shipping zip": "ship_zip",
    "shipping province name": "ship_province",
    "shipping province": "ship_province_fb",
    "shipping country": "ship_country",
    "shipping phone": "ship_phone",
    "shipping method": "metodo",
}

CAMPOS_LINEA = {"qty", "producto", "imagen", "props"}
CLAVES = (
    "pedido",
    "email",
    "phone",
    "note",
    "note_attributes",
    "risk",
    "cancelled",
    "qty",
    "producto",
    "imagen",
    "props",
    "bill_name",
    "bill_address1",
    "bill_address2",
    "bill_company",
    "bill_city",
    "bill_zip",
    "bill_province",
    "bill_country",
    "bill_phone",
    "ship_name",
    "ship_address1",
    "ship_address2",
    "ship_company",
    "ship_city",
    "ship_zip",
    "ship_province",
    "ship_country",
    "ship_phone",
    "metodo",
)


def _vacio() -> dict[str, str]:
    return {clave: "" for clave in CLAVES}


def decodificar(data: bytes) -> str:
    for codec in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            texto = data.decode(codec)
        except UnicodeDecodeError:
            continue
        primera = texto.splitlines()[0].lower() if texto.splitlines() else ""
        if "name" in primera or "email" in primera or "nombre" in primera:
            return texto
    return data.decode("utf-8", errors="replace")


def _encabezado(nombre: str) -> str:
    return re.sub(r"\s+", " ", fold(nombre or "").strip().lower())


def _rellenar(filas: list[dict[str, str]]) -> list[dict[str, str]]:
    campos = [campo for campo in CLAVES if campo not in CAMPOS_LINEA and campo != "pedido"]
    ultimo = ""
    memoria: dict[str, str] = {}
    for fila in filas:
        pedido = fila.get("pedido") or ""
        if not pedido:
            pedido = ultimo
            fila["pedido"] = pedido
        if pedido != ultimo:
            memoria = {}
            ultimo = pedido
        for campo in campos:
            if fila.get(campo):
                memoria[campo] = fila[campo]
            elif memoria.get(campo):
                fila[campo] = memoria[campo]
    return filas


def _linea(fila: dict[str, str], orden: int) -> Linea:
    props = parsear_propiedades(fila.get("props", ""))
    if not props:
        props = parsear_propiedades(fila.get("note_attributes", ""))
    return Linea(
        pedido=fila.get("pedido", ""),
        email=fila.get("email", ""),
        phone=fila.get("phone", ""),
        note=fila.get("note", ""),
        risk=fila.get("risk", ""),
        cancelled=bool(fila.get("cancelled")),
        imagen=fila.get("imagen", ""),
        producto=fila.get("producto", ""),
        cantidad=fila.get("qty") or "1",
        props=props,
        metodo=fila.get("metodo", ""),
        orden_linea=orden,
        ship=Direccion(
            name=fila.get("ship_name", ""),
            company=fila.get("ship_company", ""),
            address1=fila.get("ship_address1", ""),
            address2=fila.get("ship_address2", ""),
            city=fila.get("ship_city", ""),
            zip=fila.get("ship_zip", ""),
            province=fila.get("ship_province", ""),
            country=fila.get("ship_country", ""),
            phone=fila.get("ship_phone", ""),
        ),
        bill=Direccion(
            name=fila.get("bill_name", ""),
            company=fila.get("bill_company", ""),
            address1=fila.get("bill_address1", ""),
            address2=fila.get("bill_address2", ""),
            city=fila.get("bill_city", ""),
            zip=fila.get("bill_zip", ""),
            province=fila.get("bill_province", ""),
            country=fila.get("bill_country", ""),
            phone=fila.get("bill_phone", ""),
        ),
    )


def parsear_csv(texto: str) -> list[Linea]:
    muestra = texto[:4000]
    delimitador = ";" if muestra.count(";") > muestra.count(",") else ","
    lector = csv.DictReader(io.StringIO(texto), delimiter=delimitador)
    if not lector.fieldnames:
        return []
    mapa = [(nombre, CAMPOS.get(_encabezado(nombre))) for nombre in lector.fieldnames if nombre]
    crudas: list[dict[str, str]] = []
    for bruta in lector:
        fila = _vacio()
        for original, campo in mapa:
            if not campo:
                continue
            valor = bruta.get(original)
            valor = "" if valor is None else str(valor).strip()
            if campo.endswith("_fb"):
                base = campo[:-3]
                if valor and not fila.get(base):
                    fila[base] = valor
            elif valor:
                fila[campo] = valor
        if not any(fila.values()):
            continue
        crudas.append(fila)
    crudas = _rellenar(crudas)
    conteo: dict[str, int] = {}
    lineas: list[Linea] = []
    for fila in crudas:
        if not fila.get("pedido"):
            continue
        orden = conteo.get(fila["pedido"], 0)
        conteo[fila["pedido"]] = orden + 1
        lineas.append(_linea(fila, orden))
    totales = Counter(linea.pedido for linea in lineas)
    for linea in lineas:
        linea.n_lineas = totales[linea.pedido]
    return lineas
