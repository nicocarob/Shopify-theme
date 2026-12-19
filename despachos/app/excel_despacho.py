from __future__ import annotations

import re
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.columnas import ANCHOS_EXCEL, COLUMNAS_EXCEL, HOJA, PAISES_EXCEL
from app.estampado import texto_patch
from app.reporte import nota_amarilla

BORDE = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)
RELLENO_NOTA = PatternFill("solid", fgColor="FFF2CC")
RELLENO_ENCABEZADO = PatternFill("solid", fgColor="000000")
RELLENO_BLANCO = PatternFill("solid", fgColor="FFFFFF")
RELLENO_GRIS = PatternFill("solid", fgColor="F2F2F2")
RELLENO_VERDE = PatternFill("solid", fgColor="E2EFDA")
RELLENO_REGION = PatternFill("solid", fgColor="FFC7CE")
FUENTE_NOTA = Font(name="Arial", size=11, color="000000")
FUENTE_ENCABEZADO = Font(name="Arial", size=10, bold=True, color="FFFFFF")
FUENTE_DATO = Font(name="Arial", size=10, color="000000")
FUENTE_REGION = Font(name="Arial", size=10, bold=True, color="9C0006")
FUENTE_LINK = Font(name="Arial", size=10, color="0563C1", underline="single")
ALINEACION = Alignment(vertical="center", wrap_text=True)
ENLACE = re.compile(r"https?://\S+")


def _primer_enlace(texto: str) -> str:
    hallado = ENLACE.search(texto or "")
    return hallado.group(0) if hallado else ""


def valor_excel(fila: dict, columna: str) -> str:
    valores = fila.get("valores") or {}
    if columna == "PHOTO":
        return str(valores.get("IMAGEN") or "")
    if columna == "PRODUCT":
        return str(valores.get("PRODUCTO") or "").upper()
    if columna == "NAME":
        return str(valores.get("NOMBRE ESTAMPADO") or "").upper()
    if columna == "NUMBER":
        return str(valores.get("NUMERO ESTAMPADO") or "").upper()
    if columna == "PATCH":
        return texto_patch(str(valores.get("OPCIONES EXTRA") or ""))
    if columna == "SIZE":
        return str(valores.get("TALLA") or "")
    if columna == "USD":
        return ""
    if columna == "SHIPPING NAME":
        return str(valores.get("NOMBRE") or "")
    if columna == "MAIL":
        return str(valores.get("CORREO") or "")
    if columna == "PHONE":
        return str(valores.get("TELEFONO") or "")
    if columna == "TAX NUMBER":
        return str(valores.get("RUT") or "")
    if columna == "ZIP CODE":
        return str(valores.get("CODIGO POSTAL") or "")
    if columna == "ADDRESS":
        return str(valores.get("DIRECCION") or "")
    if columna == "STATE":
        return str(valores.get("REGION") or "")
    if columna == "CITY":
        return str(valores.get("COMUNA") or "")
    if columna == "COUNTRY":
        pais = str(fila.get("pais") or "")
        return PAISES_EXCEL.get(pais, pais.upper())
    if columna == "ORDEN":
        pedido = str(fila.get("pedido") or "").strip()
        if pedido and not pedido.startswith("#"):
            return f"#{pedido}"
        return pedido
    return ""


def construir_excel(filas: list[dict]) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = HOJA
    ultima = get_column_letter(len(COLUMNAS_EXCEL))
    hoja.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(COLUMNAS_EXCEL))
    nota = hoja.cell(1, 1, nota_amarilla(filas))
    nota.font = FUENTE_NOTA
    nota.fill = RELLENO_NOTA
    nota.alignment = Alignment(vertical="center", wrap_text=True, horizontal="left")
    for columna in range(1, len(COLUMNAS_EXCEL) + 1):
        celda = hoja.cell(1, columna)
        celda.fill = RELLENO_NOTA
    hoja.row_dimensions[1].height = 32

    for indice, titulo in enumerate(COLUMNAS_EXCEL, start=1):
        celda = hoja.cell(2, indice, titulo)
        celda.font = FUENTE_ENCABEZADO
        celda.fill = RELLENO_ENCABEZADO
        celda.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
        celda.border = BORDE
        hoja.column_dimensions[get_column_letter(indice)].width = ANCHOS_EXCEL[indice - 1]

    alterno = 0
    for desplazamiento, fila in enumerate(filas):
        numero = 3 + desplazamiento
        extranjero = fila.get("pais") in {"MX", "US"}
        if extranjero:
            relleno = RELLENO_VERDE
        else:
            relleno = RELLENO_GRIS if alterno % 2 else RELLENO_BLANCO
            alterno += 1
        for indice, columna in enumerate(COLUMNAS_EXCEL, start=1):
            texto = valor_excel(fila, columna)
            celda = hoja.cell(numero, indice)
            celda.border = BORDE
            celda.alignment = ALINEACION
            celda.fill = relleno
            celda.value = texto
            celda.number_format = "@"
            celda.font = FUENTE_DATO
            enlace = _primer_enlace(texto) if columna in {"PHOTO", "PATCH"} else ""
            if enlace:
                celda.hyperlink = enlace
                celda.font = FUENTE_LINK
            if columna == "STATE" and fila.get("region_corregida"):
                celda.fill = RELLENO_REGION
                celda.font = FUENTE_REGION
    hoja.freeze_panes = "A3"
    hoja.auto_filter.ref = f"A2:{ultima}{max(2, 2 + len(filas))}"
    buffer = BytesIO()
    libro.save(buffer)
    return buffer.getvalue()
