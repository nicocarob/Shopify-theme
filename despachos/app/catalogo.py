from __future__ import annotations

import csv
from dataclasses import dataclass
from difflib import SequenceMatcher, get_close_matches
from pathlib import Path

from app.texto import clave

RAIZ = Path(__file__).resolve().parent.parent
RUTA_COMUNAS = RAIZ / "data" / "comunas_chile.csv"

ALIAS = {
    "SANTIAGO CENTRO": "SANTIAGO",
    "STGO": "SANTIAGO",
    "SANTIAGO DE CHILE": "SANTIAGO",
    "LASERENA": "LA SERENA",
    "LA SERENNA": "LA SERENA",
    "CALERA": "LA CALERA",
    "PAIHUANO": "PAIGUANO",
    "TREGUACO": "TREHUACO",
    "SAN VICENTE DE TAGUA TAGUA": "SAN VICENTE",
    "TIL TIL": "TILTIL",
    "LLAY LLAY": "LLAILLAY",
    "LLAYLLAY": "LLAILLAY",
}

LOCALIDADES = {
    "CHICUREO": "COLINA",
    "CHAMISERO": "COLINA",
    "BATUCO": "LAMPA",
}


@dataclass(frozen=True)
class Comuna:
    nombre: str
    provincia: str
    region: str
    codigo: str


@dataclass(frozen=True)
class ResolucionComuna:
    comuna: Comuna | None
    nombre: str
    aviso: str


class Catalogo:
    def __init__(self, ruta: Path = RUTA_COMUNAS) -> None:
        self.por_nombre: dict[str, Comuna] = {}
        with ruta.open(newline="", encoding="utf-8") as archivo:
            for fila in csv.DictReader(archivo):
                comuna = Comuna(
                    nombre=fila["comuna"].strip(),
                    provincia=fila["provincia"].strip(),
                    region=fila["region"].strip(),
                    codigo=fila["codigo"].strip(),
                )
                self.por_nombre[comuna.nombre] = comuna

    def resolver(self, texto: str) -> ResolucionComuna:
        nombre = clave(texto)
        if not nombre:
            return ResolucionComuna(None, "", "Sin comuna.")
        if nombre in ALIAS:
            destino = ALIAS[nombre]
            return ResolucionComuna(
                self.por_nombre.get(destino),
                destino,
                f"Comuna ajustada: {nombre} → {destino}.",
            )
        if nombre in self.por_nombre:
            return ResolucionComuna(self.por_nombre[nombre], nombre, "")
        if nombre in LOCALIDADES:
            propuesta = LOCALIDADES[nombre]
            return ResolucionComuna(
                None,
                nombre,
                f"{nombre} no está en el catálogo. ¿La comuna es {propuesta}? No la cambié.",
            )
        if len(nombre) >= 5:
            cercanas = get_close_matches(nombre, self.por_nombre.keys(), n=1, cutoff=0.8)
            if cercanas:
                destino = cercanas[0]
                ratio = SequenceMatcher(None, nombre, destino).ratio()
                if ratio >= 0.92:
                    return ResolucionComuna(
                        self.por_nombre[destino],
                        destino,
                        f"Comuna ajustada por typo: {nombre} → {destino}.",
                    )
                return ResolucionComuna(
                    None,
                    nombre,
                    f"{nombre} no está en el catálogo. Se parece a {destino}. No la cambié.",
                )
        return ResolucionComuna(None, nombre, f"{nombre} no está en el catálogo.")

    def mencionadas(self, direccion: str, actual: str) -> list[str]:
        texto = f" {clave(direccion)} "
        if texto.strip() == "":
            return []
        ocupado = [False] * len(texto)
        halladas: list[str] = []
        for nombre in sorted(self.por_nombre, key=len, reverse=True):
            aguja = f" {nombre} "
            inicio = 0
            while True:
                posicion = texto.find(aguja, inicio)
                if posicion < 0:
                    break
                fin = posicion + len(aguja)
                if not any(ocupado[posicion:fin]):
                    for indice in range(posicion, fin):
                        ocupado[indice] = True
                    if nombre != actual:
                        halladas.append(nombre)
                inicio = posicion + 1
        return halladas


CATALOGO = Catalogo()
