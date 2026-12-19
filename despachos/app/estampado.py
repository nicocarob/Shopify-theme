from __future__ import annotations

import json
import re

from app.texto import fold

PRECIO = re.compile(
    r"\s*(?:\[\s*\+?\s*\$?\s*[\d.,]+\s*\]|\(\s*\+?\s*\$\s*[\d.,]+\s*\))"
)

FOTOS_PARCHE = {
    "espana campeon del mundo 2026": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/HNnawd7WgAAZmMy_6b1366bd-b429-4b46-9dda-736c50762f9a.png?v=1784690164",
    "mundial 2026 (2 parches oficiales)": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/real_madrid_500x_52ed0e6a-c281-4fd9-ac55-91feea4091f8.webp?v=1780978473",
    "liga chilena": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/ec162794-ea9b-412d-95fa-dd08bd42db51_500x_51581b03-3117-4d46-aa9b-5c904fd9c3ef.webp?v=1780978513",
    "libertadores (equipo campeon)": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/lalinakjsd_500x_76ae1e9b-aace-4966-b3a5-50c00f84edea.webp?v=1780978531",
    "libertadores (equipo no campeon)": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/ChatGPT_Image_9_may_2026_10_19_46_a.m._500x_b8e904b1-5c09-4985-ab89-ba294a4c6dd9.webp?v=1780978545",
    "champions league": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/championssss_500x_10653653-5c17-4e84-bc5e-16ec75b20526.webp?v=1780978567",
    "premier league": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/prmleague_500x_978589a6-b2f8-4aba-b9d6-397beb75ce9e.webp?v=1780978576",
    "la liga": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/LL_RGB_h_color.png?v=1789945181",
    "liga argentina": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/liga-argentina-logo-2026-hd-v0-yrf5dw8lg6fg1.webp?v=1789945223",
    "bundesliga": "https://cdn.shopify.com/s/files/1/0801/5098/6775/files/images_7.png?v=1789945252",
}
ETIQUETAS_PARCHE = {"parches", "parche", "patch", "patches"}


def parsear_propiedades(texto: str) -> list[tuple[str, str]]:
    crudo = (texto or "").strip()
    if not crudo:
        return []
    if crudo[0] in "[{":
        try:
            data = json.loads(crudo)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            return [(str(k), str(v)) for k, v in data.items()]
        if isinstance(data, list):
            pares = []
            for item in data:
                if isinstance(item, dict) and "key" in item:
                    pares.append((str(item.get("key") or ""), str(item.get("value") or "")))
                elif isinstance(item, dict) and "name" in item:
                    pares.append((str(item.get("name") or ""), str(item.get("value") or "")))
            if pares:
                return pares
    pares = []
    for parte in re.split(r"\s*(?:\||\n)\s*", crudo):
        if ":" not in parte:
            continue
        clave, valor = parte.split(":", 1)
        pares.append((clave.strip(), valor.strip()))
    return pares


def _ignorar(clave: str) -> bool:
    doblada = fold(clave).lstrip("_").replace(" ", "")
    if "scaladiscount" in doblada:
        return True
    return doblada.startswith("tpo") or doblada in {"tpoaddby", "tpo_add_by"}


def columnas_estampado(atributos: list[tuple[str, str]]) -> tuple[str, str, str]:
    nombres: list[str] = []
    numeros: list[str] = []
    extras: list[str] = []
    for clave, valor in atributos:
        if _ignorar(clave):
            continue
        limpio = PRECIO.sub("", valor or "")
        limpio = re.sub(r"\s+", " ", limpio).strip(" ;")
        if not limpio:
            continue
        doblada = fold(clave).replace("_", "").replace(" ", "")
        if "numero" in doblada or doblada in {"number", "dorsal", "nro", "num"}:
            numeros.append(limpio)
        elif "nombre" in doblada or doblada in {"name", "player", "jugador"}:
            nombres.append(limpio)
        else:
            etiqueta = clave.strip().lstrip("_").strip()
            extras.append(f"{etiqueta}: {limpio}")
    return (" / ".join(nombres), " / ".join(numeros), "; ".join(extras))


def foto_parche(nombre: str) -> str:
    base = fold(nombre)
    base = re.sub(r"\s+", " ", base).strip()
    return FOTOS_PARCHE.get(base, "")


def texto_patch(extras: str) -> str:
    texto = (extras or "").strip()
    if not texto:
        return "-"
    bloques: list[str] = []
    for trozo in texto.split(";"):
        trozo = trozo.strip()
        if not trozo:
            continue
        if "scaladiscount" in fold(trozo).replace(" ", "").replace("_", ""):
            if fold(trozo).replace(" ", "").replace("_", "").startswith("scaladiscount"):
                continue
        etiqueta, separador, valor = trozo.partition(":")
        if separador and fold(etiqueta).replace(" ", "") in ETIQUETAS_PARCHE:
            nombre = valor.strip()
        else:
            nombre = trozo
        nombre = re.sub(r"scaladiscount", "", nombre, flags=re.IGNORECASE)
        nombre = re.sub(r"\s+", " ", nombre).strip(" ;:-")
        if not nombre:
            continue
        urls = re.findall(r"https?://\S+", nombre)
        visible = nombre
        for url in urls:
            visible = visible.replace(url, " ")
        visible = re.sub(r"\s+", " ", visible).strip(" -")
        lineas: list[str] = []
        if visible:
            lineas.append(visible.upper())
        if urls:
            lineas.extend(urls)
        else:
            foto = foto_parche(visible)
            if foto:
                lineas.append(foto)
        if lineas:
            bloques.append("\n".join(lineas))
    return "\n".join(bloques) if bloques else "-"
