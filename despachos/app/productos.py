from __future__ import annotations

import re

from app.texto import fold

FRASES = [
    ("camiseta + short", "Kit"),
    ("camiseta+short", "Kit"),
    ("cuarta equipacion", "Fourth Kit"),
    ("edicion 30 anos", "30 Years Edition"),
    ("edicion trueno", "Trueno Edition"),
    ("edicion especial", "Special Edition"),
    ("edicion limitada", "Limited Edition"),
    ("edicion retro", "Retro Edition"),
    ("manga larga", "Long Sleeve"),
    ("sin mangas", "Sleeveless"),
    ("buzo chaqueta", "Track Jacket"),
    ("player version", "Player Version"),
    ("pre match", "Pre-Match"),
    ("pre-match", "Pre-Match"),
    ("estados unidos", "United States"),
    ("costa rica", "Costa Rica"),
    ("paises bajos", "Netherlands"),
    ("corea del sur", "South Korea"),
    ("real madrid", "Real Madrid"),
    ("manchester city", "Manchester City"),
    ("manchester united", "Manchester United"),
    ("bayern munich", "Bayern Munich"),
    ("bayern munchen", "Bayern Munich"),
    ("inter miami", "Inter Miami"),
    ("cristiano ronaldo", "Cristiano Ronaldo"),
    ("colo colo", "Colo Colo"),
    ("universidad de chile", "Universidad de Chile"),
    ("universidad catolica", "Universidad Catolica"),
    ("al nassr", "Al Nassr"),
    ("al hilal", "Al Hilal"),
    ("al ittihad", "Al Ittihad"),
    ("boca juniors", "Boca Juniors"),
    ("river plate", "River Plate"),
    ("atletico madrid", "Atletico Madrid"),
    ("atletico de madrid", "Atletico Madrid"),
    ("paris saint germain", "PSG"),
]

PALABRAS = {
    "camiseta": "Shirt",
    "jersey": "Shirt",
    "polera": "Shirt",
    "local": "Home",
    "visitante": "Away",
    "tercera": "Third",
    "cuarta": "Fourth",
    "portero": "Goalkeeper",
    "arquero": "Goalkeeper",
    "entrenamiento": "Training",
    "cortavientos": "Windbreaker",
    "short": "Short",
    "chaqueta": "Jacket",
    "buzo": "Sweatshirt",
    "poleron": "Sweatshirt",
    "dragon": "Dragon",
    "curazao": "Curacao",
    "edicion": "Edition",
    "especial": "Special",
    "retro": "Retro",
    "limitada": "Limited",
    "equipacion": "Kit",
    "espana": "Spain",
    "alemania": "Germany",
    "francia": "France",
    "japon": "Japan",
    "portugal": "Portugal",
    "brasil": "Brazil",
    "argentina": "Argentina",
    "mexico": "Mexico",
    "italia": "Italy",
    "inglaterra": "England",
    "belgica": "Belgium",
    "holanda": "Netherlands",
    "croacia": "Croatia",
    "uruguay": "Uruguay",
    "colombia": "Colombia",
    "chile": "Chile",
    "peru": "Peru",
    "ecuador": "Ecuador",
    "corea": "Korea",
    "australia": "Australia",
    "marruecos": "Morocco",
    "camerun": "Cameroon",
    "nigeria": "Nigeria",
    "suiza": "Switzerland",
    "dinamarca": "Denmark",
    "suecia": "Sweden",
    "noruega": "Norway",
    "polonia": "Poland",
    "serbia": "Serbia",
    "gales": "Wales",
    "escocia": "Scotland",
    "irlanda": "Ireland",
    "turquia": "Turkey",
    "grecia": "Greece",
    "austria": "Austria",
    "canada": "Canada",
    "qatar": "Qatar",
    "egipto": "Egypt",
    "senegal": "Senegal",
    "ghana": "Ghana",
    "tunez": "Tunisia",
    "panama": "Panama",
    "paraguay": "Paraguay",
    "bolivia": "Bolivia",
    "venezuela": "Venezuela",
    "honduras": "Honduras",
    "jamaica": "Jamaica",
}

DETENCION = {
    "de",
    "del",
    "la",
    "el",
    "los",
    "las",
    "y",
    "e",
    "o",
    "con",
    "para",
    "en",
    "al",
    "a",
    "un",
    "una",
    "the",
    "of",
    "sin",
}

EDAD_A_TALLA = {4: "16", 6: "18", 8: "20", 10: "22", 12: "24", 14: "26", 16: "28"}

TALLAS_CONOCIDAS = {
    "XXS",
    "XS",
    "S",
    "M",
    "L",
    "XL",
    "XXL",
    "XXXL",
    "2XL",
    "3XL",
    "4XL",
    "5XL",
    "16",
    "18",
    "20",
    "22",
    "24",
    "26",
    "28",
}

CONOCIDAS = {"season", "version"}
for _origen, _destino in FRASES:
    CONOCIDAS.update(fold(parte) for parte in _destino.split())
for _destino in PALABRAS.values():
    CONOCIDAS.update(fold(parte) for parte in _destino.split())


def separar_nombre(nombre: str) -> tuple[str, str]:
    if " - " in (nombre or ""):
        producto, talla = nombre.rsplit(" - ", 1)
        return producto.strip(), talla.strip()
    return (nombre or "").strip(), ""


def audiencia_de(producto: str, talla: str) -> str:
    texto = fold(f"{producto} {talla}")
    if re.search(r"\b(mujer|mujeres|femenino|femenina|dama|damas)\b", texto):
        return "Women"
    if re.search(r"\b(nino|ninos|nina|ninas|kids|infantil)\b", texto):
        return "Kids"
    if re.search(r"\b(adulto|adultos)\b", texto):
        return "Adults"
    return ""


def _quitar_audiencia(texto: str) -> str:
    patrones = [
        r"\bmujeres?\b",
        r"\bfemenin[oa]s?\b",
        r"\bdamas?\b",
        r"\bniñ[oa]s?\b",
        r"\bninos?\b",
        r"\bninas?\b",
        r"\bkids\b",
        r"\binfantil\b",
        r"\badultos?\b",
    ]
    salida = texto
    for patron in patrones:
        salida = re.sub(patron, " ", salida, flags=re.I)
    return salida


def _borde(texto: str, inicio: int, fin: int) -> bool:
    if inicio > 0 and texto[inicio - 1].isalnum():
        return False
    if fin < len(texto) and texto[fin].isalnum():
        return False
    return True


def _aplicar_frases(texto: str) -> str:
    doblado = fold(texto)
    if len(doblado) != len(texto):
        return texto
    ocupado = [False] * len(texto)
    elegidos: list[tuple[int, int, str]] = []
    for origen, destino in sorted(FRASES, key=lambda par: len(par[0]), reverse=True):
        inicio = 0
        while True:
            posicion = doblado.find(origen, inicio)
            if posicion < 0:
                break
            fin = posicion + len(origen)
            if _borde(doblado, posicion, fin) and not any(ocupado[posicion:fin]):
                ocupado[posicion:fin] = [True] * (fin - posicion)
                elegidos.append((posicion, fin, destino))
            inicio = posicion + 1
    if not elegidos:
        return texto
    partes: list[str] = []
    cursor = 0
    for inicio, fin, destino in sorted(elegidos):
        partes.append(texto[cursor:inicio])
        partes.append(destino)
        cursor = fin
    partes.append(texto[cursor:])
    return "".join(partes)


def _tokenizar(texto: str) -> tuple[str, list[str]]:
    salida: list[str] = []
    nuevos: list[str] = []
    for crudo in re.split(r"\s+", texto.strip()):
        token = crudo.strip("[](){},;:+")
        if not token:
            continue
        doblado = fold(token)
        if doblado in DETENCION:
            continue
        if doblado in PALABRAS:
            salida.append(PALABRAS[doblado])
            continue
        if doblado in CONOCIDAS or re.fullmatch(r"\d{2}/\d{2}", token) or re.fullmatch(r"\d+", token):
            salida.append(token)
            continue
        if token.isupper() and re.search(r"[A-Z]", token):
            salida.append(token)
            continue
        nuevos.append(token)
        salida.append(token)
    return " ".join(salida), nuevos


def traducir_producto(nombre_linea: str) -> dict[str, object]:
    base, talla_cruda = separar_nombre(nombre_linea)
    audiencia = audiencia_de(base, talla_cruda)
    texto = _quitar_audiencia(base).replace("[", " ").replace("]", " ")
    texto = re.sub(r"\b(\d{2})\s*/\s*(\d{2})\b", r"Season \1/\2", texto)
    texto = re.sub(r"\b[Vv]\.?\s*(20\d{2})\b", r"Version \1", texto)
    texto = _aplicar_frases(texto)
    producto, nuevos = _tokenizar(texto)
    if audiencia:
        producto = f"{producto} {audiencia}".strip()
    return {
        "producto": re.sub(r"\s+", " ", producto).strip(),
        "talla_cruda": talla_cruda,
        "audiencia": audiencia,
        "nuevos": nuevos,
    }


def limpiar_talla(talla: str) -> str:
    texto = re.sub(
        r"\s*/\s*(adultos?|niños|ninos|niñas|ninas|mujeres?|kids|women)\s*",
        "",
        talla or "",
        flags=re.I,
    )
    texto = re.sub(r"\baños?\b", "", texto, flags=re.I)
    return re.sub(r"\s+", " ", texto).strip().upper()


def aplicar_talla(talla_cruda: str, audiencia: str, nota: str) -> tuple[str, str]:
    talla = limpiar_talla(talla_cruda)
    aviso = ""
    cambio = re.search(r"cambiar\s+a\s+([A-Za-z0-9]+)", nota or "", flags=re.I)
    if cambio:
        talla = cambio.group(1).upper()
        aviso = f"La nota dice CAMBIAR A {talla}."
    if audiencia == "Kids" and talla.isdigit() and int(talla) in EDAD_A_TALLA:
        convertida = EDAD_A_TALLA[int(talla)]
        if aviso:
            aviso = f"{aviso} Talla de despacho: {convertida}."
        talla = convertida
    return talla, aviso


def anio_raro(nombre: str) -> bool:
    texto = nombre or ""
    if re.search(r"20(2[7-9]|[3-9]\d)", texto):
        return True
    return re.search(r"\b(2[7-9]|[3-9]\d)/\d{2}\b", texto) is not None
