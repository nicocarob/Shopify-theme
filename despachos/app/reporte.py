from __future__ import annotations

from app.columnas import TIENDA

ORDEN_CONFIRMAR = [
    ("correo", "Correos"),
    ("telefono", "Teléfonos"),
    ("rut", "RUT"),
    ("zip", "Códigos postales"),
    ("direccion", "Direcciones"),
    ("nota", "Notas"),
    ("facturacion", "Facturación distinta al envío"),
    ("riesgo", "Riesgo"),
    ("repetido", "Clientes repetidos"),
    ("muchos", "Pedidos con muchos productos"),
    ("talla", "Tallas raras"),
    ("lugar", "Municipalidad, Cesfam o local"),
    ("anio", "Años raros"),
    ("sin_envio", "Pedidos sin envío"),
    ("comuna", "Comunas"),
    ("pais", "País"),
]


def _plural(numero: int, uno: str, muchos: str) -> str:
    return f"{numero} {uno if numero == 1 else muchos}"


def nota_amarilla(filas: list[dict]) -> str:
    lineas = len(filas)
    regiones = len({fila["pedido"] for fila in filas if fila.get("region_corregida")})
    internacionales = len({fila["pedido"] for fila in filas if fila.get("pais") != "CL"})
    return (
        f"{TIENDA} · {_plural(lineas, 'línea', 'líneas')} · "
        f"{_plural(regiones, 'región corregida', 'regiones corregidas')} · "
        f"{_plural(internacionales, 'pedido internacional', 'pedidos internacionales')}"
    )


def _items(filas: list[dict], tipo: str) -> list[str]:
    vistos: list[str] = []
    ya: set[str] = set()
    for fila in filas:
        for aviso in fila.get("avisos") or []:
            if aviso.get("tipo") != tipo:
                continue
            if tipo in {"repetido", "muchos"}:
                texto = aviso["texto"]
            else:
                texto = f"{fila['pedido']}: {aviso['texto']}"
            if texto not in ya:
                ya.add(texto)
                vistos.append(texto)
    return vistos


def armar_reporte(filas: list[dict], excluidos: list[dict]) -> tuple[str, dict]:
    regiones = _items(filas, "region")
    confirmar = []
    estructura_confirmar = {}
    for tipo, titulo in ORDEN_CONFIRMAR:
        entradas = _items(filas, tipo)
        if not entradas:
            continue
        estructura_confirmar[titulo] = entradas
        confirmar.append(titulo)
        confirmar.extend(f"- {entrada}" for entrada in entradas)
    nuevos = _items(filas, "producto")
    fuera = []
    ya_fuera: set[str] = set()
    for item in excluidos:
        texto = f"{item['pedido']} · {item['pais']} · {item['motivo']}"
        if texto not in ya_fuera:
            ya_fuera.add(texto)
            fuera.append(texto)

    partes = ["Regiones corregidas"]
    partes.extend(f"- {linea}" for linea in regiones) if regiones else partes.append("- Ninguna.")
    partes.append("")
    partes.append("Para confirmar")
    if confirmar:
        partes.extend(confirmar)
    else:
        partes.append("- Nada.")
    partes.append("")
    partes.append("Productos nuevos")
    partes.extend(f"- {linea}" for linea in nuevos) if nuevos else partes.append("- Ninguno.")
    partes.append("")
    partes.append("Pedidos excluidos")
    partes.extend(f"- {linea}" for linea in fuera) if fuera else partes.append("- Ninguno.")
    estructura = {
        "regiones_corregidas": regiones,
        "confirmar": estructura_confirmar,
        "productos_nuevos": nuevos,
        "excluidos": fuera,
    }
    return "\n".join(partes).strip() + "\n", estructura
