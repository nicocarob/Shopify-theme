from __future__ import annotations

import csv
import io
from pathlib import Path

ENCABEZADOS = [
    "Name",
    "Email",
    "Phone",
    "Notes",
    "Note Attributes",
    "Risk Level",
    "Cancelled at",
    "Shipping Method",
    "Lineitem quantity",
    "Lineitem name",
    "Lineitem properties",
    "Lineitem image",
    "Billing Name",
    "Billing Address1",
    "Billing Address2",
    "Billing Company",
    "Billing City",
    "Billing Zip",
    "Billing Province",
    "Billing Country",
    "Billing Phone",
    "Shipping Name",
    "Shipping Address1",
    "Shipping Address2",
    "Shipping Company",
    "Shipping City",
    "Shipping Zip",
    "Shipping Province",
    "Shipping Country",
    "Shipping Phone",
]

IMAGEN_KIT = "https://cdn.shopify.com/s/files/1/ejemplo/kit-espana.jpg"
PROPS_EASIFY = (
    "_Nombre: VOZINHA [ +$1,490 ] | _Número: 7 | _Parches: Liga [ +$2.990 ] | _tpo_add_by: easify"
)


def _pedido(**datos) -> dict[str, str]:
    base = {columna: "" for columna in ENCABEZADOS}
    base.update(datos)
    return base


def _linea(nombre: str, cantidad: str = "1", props: str = "", imagen: str = "") -> dict[str, str]:
    return {"name": nombre, "qty": cantidad, "props": props, "image": imagen}


PEDIDOS = [
    (
        _pedido(
            **{
                "Name": "#1042",
                "Email": "ana@gmail.com",
                "Risk Level": "Low",
                "Shipping Name": "Ana Pérez",
                "Shipping Address1": "Av. Irarrázaval",
                "Shipping Address2": "1234",
                "Shipping Company": "12.345.678-5",
                "Shipping City": "Ñuñoa",
                "Shipping Zip": "1234560",
                "Shipping Province": "Valparaíso",
                "Shipping Country": "Chile",
                "Shipping Phone": "+56 9 8765 4321",
            }
        ),
        [_linea("Camiseta + Short España 26/27 Niños - 8 / Niños", "2", PROPS_EASIFY, IMAGEN_KIT)],
    ),
    (
        _pedido(
            **{
                "Name": "#1043",
                "Email": "luis@lacabala.cl",
                "Shipping Name": "Luis Soto",
                "Shipping Address1": "Calle Real 10",
                "Shipping Company": "11.111.111-1",
                "Shipping City": "Santiago Centro",
                "Shipping Zip": "'8320000",
                "Shipping Province": "Santiago",
                "Shipping Country": "Chile",
                "Shipping Phone": "56911112222",
                "Billing Name": "Otra Persona",
                "Billing Address1": "Otra Calle 9",
                "Billing Address2": "NO USAR ESTE DPTO",
                "Billing City": "Providencia",
                "Billing Country": "Chile",
            }
        ),
        [
            _linea("Camiseta Japón Local Manga Larga 26/27 Adultos [PLAYER VERSION] - L / Adultos"),
            _linea("Cortavientos Portugal Edición Trueno - M"),
        ],
    ),
    (
        _pedido(
            **{
                "Name": "#1044",
                "Billing Name": "María López",
                "Billing Address1": "Los Carrera",
                "Billing Address2": "50",
                "Billing Company": "20.123.456-5",
                "Billing City": "La Serena",
                "Billing Zip": "1700000LASERENA",
                "Billing Province": "Coquimbo",
                "Billing Country": "Chile",
                "Billing Phone": "+56 9 5555 6666",
            }
        ),
        [_linea("Camiseta Local Chile 24/25 Adultos - M / Adultos")],
    ),
    (
        _pedido(
            **{
                "Name": "#1045",
                "Email": "pedro@gmail.com",
                "Shipping Name": "Pedro Díaz",
                "Shipping Address1": "Departamento 12",
                "Shipping Address2": "Pasaje Los Aromos 456 ||471",
                "Shipping Company": "7.654.321-6",
                "Shipping City": "Chiguayante",
                "Shipping Zip": "4100000",
                "Shipping Province": "Biobío",
                "Shipping Country": "Chile",
                "Shipping Phone": "987654321",
            }
        ),
        [_linea("Camiseta Local Argentina Adultos - L / Adultos")],
    ),
    (
        _pedido(
            **{
                "Name": "#1046",
                "Email": "kids@lacabala.cl",
                "Notes": "por favor CAMBIAR A 14",
                "Shipping Name": "Rosa Díaz",
                "Shipping Address1": "Av. Concha y Toro 15",
                "Shipping Company": "11.111.111-1",
                "Shipping City": "Puente Alto",
                "Shipping Zip": "0000000",
                "Shipping Province": "Metropolitana",
                "Shipping Country": "Chile",
                "Shipping Phone": "56912345678",
            }
        ),
        [_linea("Camiseta + Short Francia 26/27 Niños - 8 / Niños")],
    ),
    (
        _pedido(
            **{
                "Name": "#1047",
                "Email": "chicureo@lacabala.cl",
                "Shipping Name": "Elena Soto",
                "Shipping Address1": "Camino Chicureo 88",
                "Shipping Company": "11.111.111-1",
                "Shipping City": "Chicureo",
                "Shipping Zip": "9340000",
                "Shipping Province": "Metropolitana",
                "Shipping Country": "Chile",
                "Shipping Phone": "56922223333",
            }
        ),
        [_linea("Camiseta Visitante Alemania Adultos - M")],
    ),
    (
        _pedido(
            **{
                "Name": "#1048",
                "Email": "ana@gmail.commail.com",
                "Risk Level": "High",
                "Shipping Name": "Ana Error",
                "Shipping Address1": "CESFAM Rosita Renard 100",
                "Shipping Company": "11.111.111-1",
                "Shipping City": "Maipú",
                "Shipping Zip": "9250000",
                "Shipping Province": "Región Metropolitana",
                "Shipping Country": "Chile",
                "Shipping Phone": "56933334444",
            }
        ),
        [_linea("Camiseta Auroria Local 2027 Adultos - 9")],
    ),
    (
        _pedido(
            **{
                "Name": "#1049",
                "Email": "jose@correo.mx",
                "Shipping Name": "José Hernández",
                "Shipping Address1": "Av. Juarez 100",
                "Shipping Company": "XAXX010101000",
                "Shipping City": "Nezahualcóyotl",
                "Shipping Zip": "'54900",
                "Shipping Province": "Ciudad de México",
                "Shipping Country": "Mexico",
                "Shipping Phone": "5512345678",
                "Billing Name": "Pedro",
                "Billing Address1": "Calle Falsa 123",
                "Billing City": "Santiago",
                "Billing Country": "Chile",
                "Billing Phone": "56911111111",
            }
        ),
        [_linea("Camiseta Visitante Brasil Adultos - M")],
    ),
    (
        _pedido(
            **{
                "Name": "#1050",
                "Email": "john@example.com",
                "Shipping Name": "John Miller",
                "Shipping Address1": "500 Congress Ave",
                "Shipping Company": "12.345.678-5",
                "Shipping City": "Austin",
                "Shipping Zip": "78701",
                "Shipping Province": "Texas",
                "Shipping Country": "United States",
                "Billing Name": "John Miller",
                "Billing Address1": "500 Congress Ave",
                "Billing City": "Austin",
                "Billing Zip": "78701",
                "Billing Province": "Texas",
                "Billing Country": "United States",
                "Billing Phone": "5125550100",
            }
        ),
        [_linea("Jersey Local Estados Unidos Adultos - S")],
    ),
    (
        _pedido(
            **{
                "Name": "#1060",
                "Email": "nuble@lacabala.cl",
                "Shipping Name": "Carmen Soto",
                "Shipping Address1": "Calle Libertad 12",
                "Shipping Company": "11.111.111-1",
                "Shipping City": "Chillán",
                "Shipping Zip": "170000",
                "Shipping Province": "Biobío",
                "Shipping Country": "Chile",
                "Shipping Phone": "56944445555",
            }
        ),
        [_linea("Camiseta Tercera Entrenamiento Adultos - XL")],
    ),
    (
        _pedido(
            **{
                "Name": "#1052",
                "Email": "ana@gmail.com",
                "Shipping Name": "Ana Pérez",
                "Shipping Address1": "Av. Apoquindo 300",
                "Shipping Company": "12.345.678-5",
                "Shipping City": "Las Condes",
                "Shipping Zip": "7550000",
                "Shipping Province": "Metropolitana",
                "Shipping Country": "Chile",
                "Shipping Phone": "56987654321",
            }
        ),
        [
            _linea("Camiseta Local Argentina Adultos - S"),
            _linea("Camiseta Visitante Argentina Adultos - M"),
            _linea("Camiseta Tercera Argentina Adultos - L"),
            _linea("Buzo Chaqueta Argentina Adultos - XL"),
        ],
    ),
    (
        _pedido(
            **{
                "Name": "#1000",
                "Email": "viejo@lacabala.cl",
                "Shipping Name": "Cliente Antiguo",
                "Shipping Address1": "Calle Vieja 1",
                "Shipping Company": "11.111.111-1",
                "Shipping City": "Santiago",
                "Shipping Zip": "8320000",
                "Shipping Province": "Metropolitana",
                "Shipping Country": "Chile",
                "Shipping Phone": "56900001111",
            }
        ),
        [_linea("Camiseta Local Chile Adultos - M")],
    ),
    (
        _pedido(**{"Name": "#1053", "Email": "solo@lacabala.cl"}),
        [_linea("Camiseta Local Perú Adultos - M")],
    ),
    (
        _pedido(
            **{
                "Name": "#1054",
                "Email": "nunoa@lacabala.cl",
                "Shipping Name": "Diego Núñez",
                "Shipping Address1": "Av. Irarrázaval 2000, 2000, depto 5, depto 5, cerca de Providencia, Nunoa, Chile",
                "Shipping Company": "11.111.111-1",
                "Shipping City": "Ñuñoa",
                "Shipping Zip": "8320000",
                "Shipping Province": "Metropolitana",
                "Shipping Country": "Chile",
                "Shipping Phone": "56966667777",
            }
        ),
        [_linea("Camiseta Local Uruguay Adultos - M / Adultos")],
    ),
    (
        _pedido(
            **{
                "Name": "#1055",
                "Email": "florida@lacabala.cl",
                "Shipping Name": "Laura Peña",
                "Shipping Address1": "Av. Walker Martinez 80",
                "Shipping Company": "7.654.321-6",
                "Shipping City": "La Florida",
                "Shipping Zip": "7654321",
                "Shipping Province": "Metropolitana",
                "Shipping Country": "Chile",
                "Shipping Phone": "56977778888",
            }
        ),
        [_linea("Camiseta Portero Colombia Adultos - XL")],
    ),
]


def filas_tabla() -> list[dict[str, str]]:
    filas: list[dict[str, str]] = []
    for pedido, lineas in PEDIDOS:
        primero = True
        for linea in lineas:
            fila = {columna: "" for columna in ENCABEZADOS}
            fila["Name"] = pedido["Name"]
            if primero:
                for columna, valor in pedido.items():
                    fila[columna] = valor
                primero = False
            fila["Lineitem quantity"] = linea["qty"]
            fila["Lineitem name"] = linea["name"]
            fila["Lineitem properties"] = linea["props"]
            fila["Lineitem image"] = linea["image"]
            filas.append(fila)
    return filas


def csv_texto() -> str:
    buffer = io.StringIO()
    escritor = csv.DictWriter(buffer, fieldnames=ENCABEZADOS, lineterminator="\n")
    escritor.writeheader()
    escritor.writerows(filas_tabla())
    return buffer.getvalue()


def guardar(ruta: Path | None = None) -> Path:
    destino = ruta or Path(__file__).resolve().parent.parent / "data" / "orders_export_ejemplo.csv"
    destino.write_text(csv_texto(), encoding="utf-8")
    return destino


if __name__ == "__main__":
    print(guardar())
