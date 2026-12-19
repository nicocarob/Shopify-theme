from __future__ import annotations

import re

from app.catalogo import CATALOGO
from app.columnas import COLUMNAS, CORREO_DEFECTO
from app.estampado import columnas_estampado
from app.modelos import Direccion, Linea
from app.productos import TALLAS_CONOCIDAS, anio_raro, aplicar_talla, traducir_producto
from app.reporte import armar_reporte
from app.texto import (
    clave,
    codigo_pais,
    colapsar,
    limpiar_rut,
    numero_pedido,
    parece_rut,
    region_despacho,
    regiones_compatibles,
    solo_digitos,
)

ZIPS_INVALIDOS = {"1234560", "0005526", "0000000"}
TOPE_UNIDADES = 30

CIUDADES_EDOMEX = {
    "NEZAHUALCOYOTL",
    "ECATEPEC",
    "ECATEPEC DE MORELOS",
    "NAUCALPAN",
    "NAUCALPAN DE JUAREZ",
    "TLALNEPANTLA",
    "TLALNEPANTLA DE BAZ",
    "CHIMALHUACAN",
    "TEXCOCO",
    "TOLUCA",
    "CUAUTITLAN",
    "CUAUTITLAN IZCALLI",
    "ATIZAPAN",
    "ATIZAPAN DE ZARAGOZA",
    "HUIXQUILUCAN",
    "METEPEC",
    "CHALCO",
    "IXTAPALUCA",
    "NICOLAS ROMERO",
    "TECAMAC",
    "COACALCO",
    "COACALCO DE BERRIOZABAL",
    "TULTITLAN",
    "VALLE DE CHALCO",
}

ALCALDIAS_CDMX = {
    "ALVARO OBREGON",
    "AZCAPOTZALCO",
    "BENITO JUAREZ",
    "COYOACAN",
    "CUAJIMALPA",
    "CUAJIMALPA DE MORELOS",
    "CUAUHTEMOC",
    "GUSTAVO A MADERO",
    "IZTACALCO",
    "IZTAPALAPA",
    "LA MAGDALENA CONTRERAS",
    "MAGDALENA CONTRERAS",
    "MIGUEL HIDALGO",
    "MILPA ALTA",
    "TLAHUAC",
    "TLALPAN",
    "VENUSTIANO CARRANZA",
    "XOCHIMILCO",
}

ESTADOS_US = {
    "AL": "ALABAMA",
    "AK": "ALASKA",
    "AZ": "ARIZONA",
    "AR": "ARKANSAS",
    "CA": "CALIFORNIA",
    "CO": "COLORADO",
    "CT": "CONNECTICUT",
    "DE": "DELAWARE",
    "FL": "FLORIDA",
    "GA": "GEORGIA",
    "HI": "HAWAII",
    "IA": "IOWA",
    "ID": "IDAHO",
    "IL": "ILLINOIS",
    "IN": "INDIANA",
    "KS": "KANSAS",
    "KY": "KENTUCKY",
    "LA": "LOUISIANA",
    "MA": "MASSACHUSETTS",
    "MD": "MARYLAND",
    "ME": "MAINE",
    "MI": "MICHIGAN",
    "MN": "MINNESOTA",
    "MO": "MISSOURI",
    "MS": "MISSISSIPPI",
    "MT": "MONTANA",
    "NC": "NORTH CAROLINA",
    "ND": "NORTH DAKOTA",
    "NE": "NEBRASKA",
    "NH": "NEW HAMPSHIRE",
    "NJ": "NEW JERSEY",
    "NM": "NEW MEXICO",
    "NV": "NEVADA",
    "NY": "NEW YORK",
    "OH": "OHIO",
    "OK": "OKLAHOMA",
    "OR": "OREGON",
    "PA": "PENNSYLVANIA",
    "RI": "RHODE ISLAND",
    "SC": "SOUTH CAROLINA",
    "SD": "SOUTH DAKOTA",
    "TN": "TENNESSEE",
    "TX": "TEXAS",
    "UT": "UTAH",
    "VA": "VIRGINIA",
    "VT": "VERMONT",
    "WA": "WASHINGTON",
    "WI": "WISCONSIN",
    "WV": "WEST VIRGINIA",
    "WY": "WYOMING",
    "DC": "DISTRITO DE COLUMBIA",
}


def _aviso(tipo: str, texto: str) -> dict[str, str]:
    return {"tipo": tipo, "texto": texto}


def _pais_de(linea: Linea) -> str:
    if linea.ship.country.strip():
        return codigo_pais(linea.ship.country) or "XX"
    if linea.bill.country.strip():
        return codigo_pais(linea.bill.country) or "XX"
    return "CL"


def _correo(email: str, defecto: str) -> tuple[str, list[dict]]:
    correo = colapsar(email)
    if not correo:
        return defecto, [_aviso("correo", f"Sin correo. Se usó {defecto}.")]
    bajo = correo.lower()
    avisos = []
    raro = (
        "commail" in bajo
        or ".com.com" in bajo
        or ".." in bajo
        or any(fragmento in bajo for fragmento in ("gmial", "gmal.com", "hotmal", "yaho.com", "outlok"))
        or bajo.endswith(".con")
        or bool(re.search(r"\.com[a-z]{2,}$", bajo))
    )
    if raro or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", bajo):
        avisos.append(_aviso("correo", f"Correo para revisar: {correo}."))
    return correo, avisos


def _telefono(crudo: str, pais: str) -> str:
    digitos = solo_digitos(crudo)
    if not digitos:
        return ""
    if pais == "CL":
        if not digitos.startswith("569"):
            digitos = "569" + digitos
    elif pais == "MX":
        if len(digitos) == 10:
            digitos = "52" + digitos
    elif pais == "US" and not digitos.startswith("1"):
        digitos = "1" + digitos
    return digitos


def _preparar_zip(crudo: str) -> tuple[str, str]:
    texto = (crudo or "").strip().lstrip("'’`´ ")
    texto = texto.replace(" ", "").replace(".", "")
    pegado = re.fullmatch(r"(\d{7})[A-Za-z]+", texto)
    if pegado:
        return pegado.group(1), "Se limpió texto pegado al código postal."
    if re.fullmatch(r"\d{7}", texto):
        return texto, ""
    return "", ""


def _zip_es_rut(zip_code: str, rut: str) -> bool:
    if not zip_code or not rut:
        return False
    if "K" in zip_code.upper():
        return True
    cuerpo = rut[:-1] if len(rut) >= 2 else rut
    return zip_code == rut or zip_code == cuerpo


def _zip_chile(crudo: str, codigo_catalogo: str, rut: str) -> tuple[str, list[dict]]:
    limpio, aviso_limpieza = _preparar_zip(crudo)
    sirve = bool(limpio) and limpio not in ZIPS_INVALIDOS and set(limpio) != {"0"} and not _zip_es_rut(limpio, rut)
    if sirve:
        avisos = [_aviso("zip", aviso_limpieza)] if aviso_limpieza else []
        if codigo_catalogo and limpio != codigo_catalogo:
            avisos.append(
                _aviso(
                    "zip",
                    f"El código {limpio} no es el de la comuna. El catálogo tiene {codigo_catalogo}.",
                )
            )
        return limpio, avisos
    if codigo_catalogo:
        mostrado = (crudo or "").strip() or "vacío"
        return codigo_catalogo, [
            _aviso("zip", f"El código {mostrado} no sirve. Se usó {codigo_catalogo} del catálogo.")
        ]
    return "", [_aviso("zip", "Sin código postal usable y la comuna no está en el catálogo.")]


def _zip_extranjero(crudo: str) -> tuple[str, list[dict]]:
    texto = (crudo or "").strip().lstrip("'’`´ ")
    digitos = solo_digitos(texto)
    if len(digitos) >= 5:
        aviso = [] if len(digitos) == 5 else [_aviso("zip", "Se dejaron 5 dígitos del código postal.")]
        return digitos[:5], aviso
    if digitos:
        return digitos, [_aviso("zip", "El código postal debiera tener 5 dígitos.")]
    return "", [_aviso("zip", "Sin código postal.")]


def _parece_depto(texto: str) -> bool:
    return bool(
        re.match(
            r"^(departamento|depto|dpto|casa|oficina|block|torre|piso|parcela)\b",
            clave(texto).lower(),
        )
    )


def _solo_numero(texto: str) -> bool:
    return bool(re.fullmatch(r"\d+", (texto or "").strip()))


def _quitar_blue(texto: str) -> tuple[str, bool]:
    limpio, cambios = re.subn(r"\s*\|\|\s*\d+\s*", " ", texto or "")
    return colapsar(limpio), cambios > 0


def _unir_direccion(calle: str, complemento: str) -> str:
    partes = []
    if calle:
        partes.append(calle)
    if complemento:
        if _solo_numero(complemento):
            partes.append(f"NUMERO {complemento.strip()}")
        else:
            partes.append(complemento)
    texto = ", ".join(partes)
    texto = re.sub(r"\s*,\s*", ", ", texto)
    texto = re.sub(r"(,\s*)+", ", ", texto)
    return colapsar(texto).strip(" ,")


def _armar_direccion(ship: Direccion, bill: Direccion) -> tuple[str, list[dict], bool]:
    avisos: list[dict] = []
    calle = ship.address1.strip()
    complemento = ship.address2.strip()
    uso_facturacion = False
    if not calle:
        calle = bill.address1.strip()
        complemento = bill.address2.strip()
        if calle or complemento:
            uso_facturacion = True
    calle, blue_calle = _quitar_blue(calle)
    complemento, blue_comp = _quitar_blue(complemento)
    if blue_calle or blue_comp:
        avisos.append(_aviso("direccion", "Se quitó el código de retiro Blue Express."))
    if _parece_depto(calle) and complemento and not _solo_numero(complemento) and re.search(r"[A-Za-z]", complemento):
        calle, complemento = complemento, calle
        avisos.append(_aviso("direccion", "La dirección venía invertida (depto en la calle). Se ordenó."))
    if uso_facturacion:
        avisos.append(_aviso("facturacion", "El envío venía sin calle. Se usó la facturación."))
    return _unir_direccion(calle, complemento), avisos, uso_facturacion


def _sugerencias_direccion(direccion: str, comuna: str) -> list[dict]:
    avisos = []
    normal = clave(direccion)
    if comuna and (normal.endswith(comuna) or normal.endswith(f"{comuna} CHILE")):
        avisos.append(_aviso("direccion", "La comuna va al final de la calle. No la borré."))
    if normal.endswith("CHILE") or normal.endswith(f"{comuna} CHILE" if comuna else "CHILE"):
        avisos.append(_aviso("direccion", "La dirección termina en Chile. No la borré."))
    numeros = re.findall(r"\d{2,}", direccion)
    if any(numeros.count(numero) >= 2 for numero in set(numeros)):
        avisos.append(_aviso("direccion", "Hay un número repetido en la calle. No lo borré."))
    deptos = re.findall(r"(?:departamento|depto|dpto)\.?\s*(\d+)", direccion, flags=re.I)
    if len(deptos) >= 2 and len(set(deptos)) < len(deptos):
        avisos.append(_aviso("direccion", "El depto está repetido. No lo borré."))
    return avisos


def _lugar_raro(texto: str) -> bool:
    return bool(
        re.search(
            r"\b(municipalidad|cesfam|consultorio|posta|local|tienda|minimarket|almacen|botilleria)\b",
            clave(texto).lower(),
        )
    )


def _estado_mexico(texto: str) -> str:
    nombre = clave(texto)
    if nombre in {"CDMX", "DF", "D F", "DISTRITO FEDERAL", "CIUDAD DE MEXICO", "MEXICO DF", "MEXICO D F"}:
        return "CIUDAD DE MEXICO"
    if nombre in {"ESTADO DE MEXICO", "EDOMEX", "EDO DE MEXICO", "EDO MEXICO", "MEXICO"}:
        return "ESTADO DE MEXICO"
    return nombre


def _ciudad_mexico(texto: str) -> str:
    sin_h = re.sub(r"(?i)^h\.\s*", "", (texto or "").strip())
    nombre = clave(sin_h)
    if nombre in {"MATAMOROS", "HEROICA MATAMOROS", "H MATAMOROS"}:
        return "MATAMOROS"
    if nombre in {"CDMX", "DF", "DISTRITO FEDERAL", "CIUDAD DE MEXICO"}:
        return "CIUDAD DE MEXICO"
    return nombre


def _elegir(principal: str, respaldo: str) -> tuple[str, bool]:
    if principal.strip():
        return principal.strip(), False
    if respaldo.strip():
        return respaldo.strip(), True
    return "", False


def _cantidad(texto: str) -> tuple[int, str]:
    crudo = (texto or "").strip()
    if re.fullmatch(r"\d+", crudo):
        return int(crudo), ""
    if re.fullmatch(r"\d+\.0+", crudo):
        return int(crudo.split(".", 1)[0]), ""
    return 1, f"Cantidad rara ({crudo or 'vacía'}). Se dejó en 1."


def _risk_medio_alto(riesgo: str) -> bool:
    return (riesgo or "").strip().lower() in {"medium", "high", "medio", "alto"}


def _ubicacion_chile(linea: Linea, direccion: str) -> tuple[dict, list[dict], bool]:
    avisos: list[dict] = []
    ciudad_origen, _ = _elegir(linea.ship.city, linea.bill.city)
    provincia_origen, _ = _elegir(linea.ship.province, linea.bill.province)
    resolucion = CATALOGO.resolver(ciudad_origen)
    if resolucion.aviso and resolucion.aviso != "Sin comuna.":
        avisos.append(_aviso("comuna", resolucion.aviso))
    elif resolucion.aviso == "Sin comuna.":
        avisos.append(_aviso("comuna", resolucion.aviso))
    comuna = resolucion.nombre
    region_shop = region_despacho(provincia_origen)
    corregida = False
    if resolucion.comuna:
        if regiones_compatibles(region_shop, resolucion.comuna.region):
            region = region_shop or resolucion.comuna.region
        else:
            region = resolucion.comuna.region
            corregida = True
            avisos.append(
                _aviso(
                    "region",
                    f"Región {region_shop or 'vacía'} no calza con {comuna}. Quedó {region}.",
                )
            )
        codigo = resolucion.comuna.codigo
    else:
        region = region_shop
        codigo = ""
    otras = CATALOGO.mencionadas(direccion, comuna)
    if otras:
        avisos.append(
            _aviso(
                "direccion",
                f"La calle nombra otra comuna ({', '.join(otras)}). No la cambié.",
            )
        )
    avisos.extend(_sugerencias_direccion(direccion, comuna))
    return {"region": region, "comuna": comuna, "ciudad": comuna, "codigo": codigo}, avisos, corregida


def _ubicacion_extranjera(linea: Linea, pais: str) -> tuple[dict, list[dict], bool]:
    avisos: list[dict] = []
    ciudad_cruda, _ = _elegir(linea.ship.city, linea.bill.city)
    provincia_cruda, _ = _elegir(linea.ship.province, linea.bill.province)
    corregida = False
    if pais == "MX":
        ciudad = _ciudad_mexico(ciudad_cruda)
        region = _estado_mexico(provincia_cruda)
        if ciudad in CIUDADES_EDOMEX and region != "ESTADO DE MEXICO":
            avisos.append(
                _aviso(
                    "region",
                    f"{ciudad} no calza con {region or 'el estado'}. Quedó ESTADO DE MEXICO.",
                )
            )
            region = "ESTADO DE MEXICO"
            corregida = True
        elif ciudad in ALCALDIAS_CDMX and region != "CIUDAD DE MEXICO":
            avisos.append(
                _aviso(
                    "region",
                    f"{ciudad} no calza con {region or 'el estado'}. Quedó CIUDAD DE MEXICO.",
                )
            )
            region = "CIUDAD DE MEXICO"
            corregida = True
    else:
        ciudad = clave(ciudad_cruda)
        region = clave(provincia_cruda)
        if pais == "US":
            region = ESTADOS_US.get(region, region)
    return {"region": region, "comuna": ciudad, "ciudad": ciudad, "codigo": ""}, avisos, corregida


def _expandir(linea: Linea, pais: str, correo_tienda: str) -> list[dict]:
    avisos: list[dict] = []
    if not linea.ship.country.strip() and not linea.bill.country.strip():
        avisos.append(_aviso("pais", "El pedido no trae país."))
    nombre, nombre_bill = _elegir(linea.ship.name, linea.bill.name)
    if not linea.ship.name.strip() and linea.bill.name.strip():
        avisos.append(_aviso("facturacion", "El nombre se tomó de la facturación."))
    correo, avisos_correo = _correo(linea.email, correo_tienda)
    avisos.extend(avisos_correo)

    telefono_crudo = linea.ship.phone.strip()
    if not telefono_crudo and linea.bill.phone.strip():
        telefono_crudo = linea.bill.phone.strip()
        avisos.append(_aviso("telefono", "El teléfono se tomó de la facturación."))
    elif not telefono_crudo and linea.phone.strip():
        telefono_crudo = linea.phone.strip()
        avisos.append(_aviso("telefono", "El teléfono se tomó del pedido."))
    telefono = _telefono(telefono_crudo, pais)
    if not telefono:
        avisos.append(_aviso("telefono", "Sin teléfono."))

    rut = ""
    if pais == "CL":
        rut_crudo, _ = _elegir(linea.ship.company, linea.bill.company)
        rut = limpiar_rut(rut_crudo)
        if not rut:
            avisos.append(_aviso("rut", "RUT vacío."))
        elif not parece_rut(rut):
            avisos.append(_aviso("rut", f"Esto no parece un RUT: {rut}."))
    zip_crudo, _ = _elegir(linea.ship.zip, linea.bill.zip)

    direccion, avisos_dir, _ = _armar_direccion(linea.ship, linea.bill)
    avisos.extend(avisos_dir)
    if not direccion:
        avisos.append(_aviso("sin_envio", "Pedido sin dirección de envío."))
    if _lugar_raro(" ".join([direccion, linea.ship.name, linea.ship.company, linea.metodo])):
        avisos.append(_aviso("lugar", "El envío nombra municipalidad, Cesfam o un local."))

    if pais == "CL":
        ubicacion, avisos_ubicacion, corregida = _ubicacion_chile(linea, direccion)
        codigo, avisos_zip = _zip_chile(zip_crudo, ubicacion["codigo"], rut)
    else:
        ubicacion, avisos_ubicacion, corregida = _ubicacion_extranjera(linea, pais)
        codigo, avisos_zip = _zip_extranjero(zip_crudo)
    avisos.extend(avisos_ubicacion)
    avisos.extend(avisos_zip)

    if (
        linea.ship.country.strip()
        and linea.bill.country.strip()
        and codigo_pais(linea.ship.country) != codigo_pais(linea.bill.country)
    ):
        avisos.append(_aviso("facturacion", "Facturación de otro país. Se usó el envío."))
    elif linea.ship.address1.strip() and linea.bill.address1.strip() and (
        clave(linea.ship.city) != clave(linea.bill.city)
        or clave(linea.ship.address1) != clave(linea.bill.address1)
    ):
        avisos.append(_aviso("facturacion", "La facturación no coincide con el envío. Se usó el envío."))

    traduccion = traducir_producto(linea.producto)
    talla, aviso_talla = aplicar_talla(
        str(traduccion["talla_cruda"]),
        str(traduccion["audiencia"]),
        linea.note,
    )
    if linea.note.strip():
        extra = f" {aviso_talla}" if aviso_talla else ""
        avisos.append(_aviso("nota", f"Nota: {colapsar(linea.note)}.{extra}".replace("..", ".")))
    elif aviso_talla:
        avisos.append(_aviso("nota", aviso_talla))
    if anio_raro(linea.producto):
        avisos.append(_aviso("anio", "El producto trae un año raro (2027 o posterior)."))
    for termino in traduccion["nuevos"]:
        avisos.append(_aviso("producto", f"Término sin diccionario: {termino}."))
    if talla and talla not in TALLAS_CONOCIDAS:
        avisos.append(_aviso("talla", f"Talla rara: {talla}."))
    elif not talla:
        avisos.append(_aviso("talla", "Sin talla."))
    if _risk_medio_alto(linea.risk):
        avisos.append(_aviso("riesgo", f"Riesgo {linea.risk.strip()}."))

    nombre_estampado, numero_estampado, extras = columnas_estampado(linea.props)
    unidades, aviso_cantidad = _cantidad(linea.cantidad)
    if aviso_cantidad:
        avisos.append(_aviso("cantidad", aviso_cantidad))
    if unidades < 1:
        avisos.append(_aviso("cantidad", "Cantidad 0. La línea no se exportó."))
        return []
    if unidades > TOPE_UNIDADES:
        avisos.append(_aviso("cantidad", f"Cantidad {unidades} recortada a {TOPE_UNIDADES}."))
        unidades = TOPE_UNIDADES

    imagen = (linea.imagen or "").strip()
    valores_base = {
        "NOMBRE": nombre,
        "CORREO": correo,
        "TELEFONO": telefono,
        "RUT": rut,
        "CODIGO POSTAL": codigo,
        "DIRECCION": direccion,
        "REGION": ubicacion["region"],
        "COMUNA": ubicacion["comuna"],
        "CIUDAD": ubicacion["ciudad"],
        "PRODUCTO": traduccion["producto"],
        "TALLA": talla,
        "IMAGEN": imagen,
        "NOMBRE ESTAMPADO": nombre_estampado,
        "NUMERO ESTAMPADO": numero_estampado,
        "OPCIONES EXTRA": extras,
    }
    pedido_num = numero_pedido(linea.pedido)
    filas = []
    for unidad in range(1, unidades + 1):
        filas.append(
            {
                "id": f"{pedido_num}-{linea.orden_linea}-{unidad}",
                "pedido": linea.pedido,
                "pedido_num": pedido_num,
                "pais": pais,
                "orden_linea": linea.orden_linea,
                "unidad": unidad,
                "n_lineas": linea.n_lineas,
                "region_corregida": corregida,
                "avisos": [dict(aviso) for aviso in avisos],
                "valores": {**valores_base, "CANTIDAD": 1},
            }
        )
    return filas


def _cerrar(filas: list[dict], correo_tienda: str) -> None:
    for fila in filas:
        fila["avisos"] = [aviso for aviso in fila["avisos"] if aviso["tipo"] not in {"repetido", "muchos"}]
    for fila in filas:
        if fila["n_lineas"] >= 4:
            fila["avisos"].append(
                _aviso("muchos", f"Pedido {fila['pedido']} trae {fila['n_lineas']} productos.")
            )
    grupos: dict[str, set[str]] = {}
    for fila in filas:
        correo = (fila["valores"]["CORREO"] or "").strip().lower()
        if correo and correo != correo_tienda.strip().lower():
            llave = f"mail:{correo}"
        else:
            llave = f"persona:{clave(fila['valores']['NOMBRE'])}|{fila['valores']['TELEFONO']}"
        grupos.setdefault(llave, set()).add(fila["pedido"])
    for fila in filas:
        correo = (fila["valores"]["CORREO"] or "").strip().lower()
        if correo and correo != correo_tienda.strip().lower():
            llave = f"mail:{correo}"
        else:
            llave = f"persona:{clave(fila['valores']['NOMBRE'])}|{fila['valores']['TELEFONO']}"
        pedidos = grupos[llave]
        if len(pedidos) > 1:
            lista = ", ".join(sorted(pedidos, key=numero_pedido))
            fila["avisos"].append(_aviso("repetido", f"Cliente repetido en {lista}."))


def ordenar(filas: list[dict]) -> list[dict]:
    return sorted(
        filas,
        key=lambda fila: (
            0 if fila.get("pais") == "CL" else 1,
            int(fila.get("pedido_num") or 0),
            int(fila.get("orden_linea") or 0),
            int(fila.get("unidad") or 0),
        ),
    )


def procesar(
    lineas: list[Linea],
    cortes: dict[str, int] | None = None,
    correo_tienda: str = CORREO_DEFECTO,
) -> dict:
    cortes = {pais: int(valor or 0) for pais, valor in (cortes or {}).items()}
    grupos: dict[str, list[Linea]] = {}
    orden_grupos: list[str] = []
    for linea in lineas:
        if linea.pedido not in grupos:
            orden_grupos.append(linea.pedido)
            grupos[linea.pedido] = []
        grupos[linea.pedido].append(linea)

    incluidas: list[Linea] = []
    excluidos: list[dict] = []
    for pedido in orden_grupos:
        bloque = grupos[pedido]
        pais = _pais_de(bloque[0])
        if any(linea.cancelled for linea in bloque):
            excluidos.append({"pedido": pedido, "pais": pais, "motivo": "anulado"})
            continue
        corte = int(cortes.get(pais) or 0)
        if corte and numero_pedido(pedido) <= corte:
            excluidos.append({"pedido": pedido, "pais": pais, "motivo": f"bajo el corte {corte}"})
            continue
        incluidas.extend(bloque)

    filas: list[dict] = []
    for linea in incluidas:
        filas.extend(_expandir(linea, _pais_de(linea), correo_tienda))
    filas = ordenar(filas)
    _cerrar(filas, correo_tienda)
    texto, estructura = armar_reporte(filas, excluidos)
    return {"filas": filas, "excluidos": excluidos, "reporte": texto, "estructura": estructura}


def aplicar_ediciones(filas: list[dict], cambios: list[dict]) -> list[dict]:
    por_id = {fila["id"]: fila for fila in filas}
    relacion = {
        "CORREO": "correo",
        "TELEFONO": "telefono",
        "RUT": "rut",
        "CODIGO POSTAL": "zip",
        "DIRECCION": "direccion",
        "REGION": "region",
        "COMUNA": "comuna",
        "CIUDAD": "comuna",
        "PRODUCTO": "producto",
        "TALLA": "talla",
        "NOMBRE": "facturacion",
    }
    for cambio in cambios:
        fila = por_id.get(str(cambio.get("id")))
        if not fila:
            continue
        for columna, valor in (cambio.get("valores") or {}).items():
            if columna not in COLUMNAS:
                continue
            if columna == "CANTIDAD":
                try:
                    nuevo = int(valor)
                except (TypeError, ValueError):
                    nuevo = 1
            else:
                nuevo = "" if valor is None else str(valor)
            if str(fila["valores"].get(columna, "")) == str(nuevo):
                continue
            fila["valores"][columna] = nuevo
            tipo = relacion.get(columna)
            if tipo:
                fila["avisos"] = [aviso for aviso in fila["avisos"] if aviso["tipo"] != tipo]
            if columna == "REGION":
                fila["region_corregida"] = False
    return filas
