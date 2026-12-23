from __future__ import annotations

import io
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.catalogo import CATALOGO
from app.columnas import ANCHOS_EXCEL, ARCHIVO_EXCEL, COLUMNAS_EXCEL
from app.estampado import texto_patch
from app.ejemplo import csv_texto
from app.estado import Estado
from app.excel_despacho import construir_excel
from app.leer_csv import parsear_csv
from app.main import app
from app.motor import procesar
from app.productos import traducir_producto
from app.shopify_api import filtrar_numeros, lineas_de_pedido, ventana_chile
from app.texto import region_despacho


def _filas(cortes=None):
    return procesar(parsear_csv(csv_texto()), cortes or {"CL": 0, "MX": 0, "US": 0})["filas"]


def _por(filas, correo, producto_contiene=""):
    encontradas = []
    for fila in filas:
        if fila["valores"]["CORREO"] != correo:
            continue
        if producto_contiene and producto_contiene not in fila["valores"]["PRODUCTO"]:
            continue
        encontradas.append(fila)
    return encontradas


def _tipos(fila):
    return {aviso["tipo"] for aviso in fila["avisos"]}


def test_catalogo_tiene_las_comunas():
    assert len(CATALOGO.por_nombre) == 346
    assert CATALOGO.por_nombre["NUNOA"].codigo == "7750000"
    assert CATALOGO.por_nombre["NUNOA"].region == "METROPOLITANA"
    assert CATALOGO.por_nombre["CHILLAN"].region == "NUBLE"


def test_regiones_chilenas():
    assert region_despacho("Libertador General Bernardo O'Higgins") == "OHIGGINS"
    assert region_despacho("Santiago") == "METROPOLITANA"
    assert region_despacho("Región Metropolitana de Santiago") == "METROPOLITANA"
    assert region_despacho("La Araucanía") == "ARAUCANIA"
    assert region_despacho("Ñuble") == "NUBLE"
    assert region_despacho("O'Higgins") == "OHIGGINS"


def test_publico_sale_de_la_talla():
    traducido = traducir_producto("Camiseta Local Real Madrid - L / Adultos")
    assert traducido["producto"] == "Shirt Home Real Madrid Adults"
    assert traducido["audiencia"] == "Adults"
    assert traducido["nuevos"] == []


def test_ejemplo_cubre_las_reglas():
    resultado = procesar(parsear_csv(csv_texto()))
    filas = resultado["filas"]
    kit = _por(filas, "ana@gmail.com", "Kit Spain")
    assert len(kit) == 2
    assert all(fila["valores"]["CANTIDAD"] == 1 for fila in kit)
    assert kit[0]["valores"]["PRODUCTO"] == "Kit Spain Season 26/27 Kids"
    assert kit[0]["valores"]["TALLA"] == "20"
    assert kit[0]["valores"]["NOMBRE ESTAMPADO"] == "VOZINHA"
    assert kit[0]["valores"]["NUMERO ESTAMPADO"] == "7"
    assert kit[0]["valores"]["OPCIONES EXTRA"] == "Parches: Liga"
    assert "[ +$" not in kit[0]["valores"]["OPCIONES EXTRA"]
    assert kit[0]["valores"]["DIRECCION"] == "Av. Irarrázaval, NUMERO 1234"
    assert kit[0]["valores"]["COMUNA"] == "NUNOA"
    assert kit[0]["valores"]["CIUDAD"] == "NUNOA"
    assert kit[0]["valores"]["REGION"] == "METROPOLITANA"
    assert kit[0]["region_corregida"] is True
    assert kit[0]["valores"]["TELEFONO"] == "56987654321"
    assert kit[0]["valores"]["RUT"] == "123456785"
    assert kit[0]["valores"]["CODIGO POSTAL"] == "7750000"
    assert kit[0]["valores"]["IMAGEN"].startswith("https://")

    japon = _por(filas, "luis@lacabala.cl", "Long Sleeve")[0]
    assert japon["valores"]["PRODUCTO"] == "Shirt Japan Home Long Sleeve Season 26/27 Player Version Adults"
    assert japon["valores"]["TALLA"] == "L"
    assert japon["valores"]["NOMBRE"] == "Luis Soto"
    assert japon["valores"]["DIRECCION"] == "Calle Real 10"
    assert "NO USAR" not in japon["valores"]["DIRECCION"]
    assert japon["valores"]["COMUNA"] == "SANTIAGO"
    assert japon["region_corregida"] is False
    assert japon["valores"]["CODIGO POSTAL"] == "8320000"
    viento = _por(filas, "luis@lacabala.cl", "Windbreaker")[0]
    assert viento["valores"]["CORREO"] == "luis@lacabala.cl"
    assert viento["valores"]["PRODUCTO"] == "Windbreaker Portugal Trueno Edition"
    assert any(aviso["tipo"] == "facturacion" for aviso in japon["avisos"])

    serena = _por(filas, "avisos@lacabala.cl")[0]
    assert serena["valores"]["NOMBRE"] == "María López"
    assert serena["valores"]["DIRECCION"] == "Los Carrera, NUMERO 50"
    assert serena["valores"]["COMUNA"] == "LA SERENA"
    assert serena["valores"]["REGION"] == "COQUIMBO"
    assert serena["valores"]["CODIGO POSTAL"] == "1700000"
    assert serena["valores"]["TELEFONO"] == "56955556666"
    assert serena["valores"]["RUT"] == "201234565"
    assert "correo" in _tipos(serena)
    assert any("texto pegado" in aviso["texto"] for aviso in serena["avisos"])

    invertida = _por(filas, "pedro@gmail.com")[0]
    assert invertida["valores"]["DIRECCION"] == "Pasaje Los Aromos 456, Departamento 12"
    assert "||" not in invertida["valores"]["DIRECCION"]
    assert invertida["valores"]["TELEFONO"] == "569987654321"
    assert any("invertida" in aviso["texto"] for aviso in invertida["avisos"])
    assert any("Blue Express" in aviso["texto"] for aviso in invertida["avisos"])

    cambio = _por(filas, "kids@lacabala.cl")[0]
    assert cambio["valores"]["TALLA"] == "26"
    assert cambio["valores"]["PRODUCTO"] == "Kit France Season 26/27 Kids"
    assert cambio["valores"]["CODIGO POSTAL"] == "8150000"
    assert any("CAMBIAR A 14" in aviso["texto"] for aviso in cambio["avisos"])

    chicureo = _por(filas, "chicureo@lacabala.cl")[0]
    assert chicureo["valores"]["COMUNA"] == "CHICUREO"
    assert any("COLINA" in aviso["texto"] and "No la cambié" in aviso["texto"] for aviso in chicureo["avisos"])

    rara = _por(filas, "ana@gmail.commail.com")[0]
    assert rara["valores"]["CORREO"] == "ana@gmail.commail.com"
    assert rara["valores"]["PRODUCTO"] == "Shirt Auroria Home 2027 Adults"
    assert rara["valores"]["TALLA"] == "9"
    assert rara["valores"]["COMUNA"] == "MAIPU"
    assert "correo" in _tipos(rara)
    assert "riesgo" in _tipos(rara)
    assert "lugar" in _tipos(rara)
    assert "anio" in _tipos(rara)
    assert "talla" in _tipos(rara)
    assert "producto" in _tipos(rara)

    mexico = _por(filas, "jose@correo.mx")[0]
    assert mexico["pais"] == "MX"
    assert mexico["valores"]["RUT"] == ""
    assert mexico["valores"]["REGION"] == "ESTADO DE MEXICO"
    assert mexico["valores"]["COMUNA"] == "NEZAHUALCOYOTL"
    assert mexico["valores"]["CIUDAD"] == "NEZAHUALCOYOTL"
    assert mexico["region_corregida"] is True
    assert mexico["valores"]["TELEFONO"] == "525512345678"
    assert mexico["valores"]["CODIGO POSTAL"] == "54900"
    assert mexico["valores"]["NOMBRE"] == "José Hernández"
    assert "Calle Falsa" not in mexico["valores"]["DIRECCION"]
    assert mexico["valores"]["PRODUCTO"] == "Shirt Away Brazil Adults"

    usa = _por(filas, "john@example.com")[0]
    assert usa["pais"] == "US"
    assert usa["valores"]["RUT"] == ""
    assert usa["valores"]["REGION"] == "TEXAS"
    assert usa["valores"]["COMUNA"] == "AUSTIN"
    assert usa["valores"]["TELEFONO"] == "15125550100"
    assert usa["valores"]["CODIGO POSTAL"] == "78701"
    assert usa["valores"]["PRODUCTO"] == "Shirt Home United States Adults"

    nuble = _por(filas, "nuble@lacabala.cl")[0]
    assert nuble["valores"]["REGION"] == "BIOBIO"
    assert nuble["region_corregida"] is False
    assert nuble["valores"]["COMUNA"] == "CHILLAN"
    assert nuble["valores"]["CODIGO POSTAL"] == "3780000"
    assert nuble["valores"]["PRODUCTO"] == "Shirt Third Training Adults"

    muchos = _por(filas, "ana@gmail.com", "Track Jacket")
    assert len(_por(filas, "ana@gmail.com")) == 6
    assert any(aviso["tipo"] == "muchos" for aviso in muchos[0]["avisos"])
    assert any("repetido" == aviso["tipo"] for aviso in kit[0]["avisos"])

    duda = _por(filas, "nunoa@lacabala.cl")[0]
    assert duda["valores"]["CODIGO POSTAL"] == "8320000"
    assert duda["region_corregida"] is False
    assert any("7750000" in aviso["texto"] for aviso in duda["avisos"])
    assert any("PROVIDENCIA" in aviso["texto"] for aviso in duda["avisos"])
    assert any("número repetido" in aviso["texto"] for aviso in duda["avisos"])
    assert any("depto" in aviso["texto"] for aviso in duda["avisos"])
    assert any("Chile" in aviso["texto"] for aviso in duda["avisos"])
    assert any("comuna va al final" in aviso["texto"] for aviso in duda["avisos"])

    florida = _por(filas, "florida@lacabala.cl")[0]
    assert florida["valores"]["CODIGO POSTAL"] == "8240000"
    assert florida["valores"]["PRODUCTO"] == "Shirt Goalkeeper Colombia Adults"
    assert any("no sirve" in aviso["texto"] for aviso in florida["avisos"])

    sin_envio = _por(filas, "solo@lacabala.cl")[0]
    assert sin_envio["valores"]["DIRECCION"] == ""
    assert "sin_envio" in _tipos(sin_envio)
    assert sin_envio["pais"] == "CL"

    numeros = [fila["pedido_num"] for fila in filas]
    assert numeros.index(1049) > numeros.index(1060)
    assert numeros.index(1050) > numeros.index(1049)
    assert all(fila["pais"] == "CL" for fila in filas if fila["pedido_num"] < 1049 or fila["pedido_num"] in {1052, 1053, 1054, 1055, 1060, 1000})

    texto = resultado["reporte"]
    assert "Regiones corregidas" in texto
    assert "Auroria" in texto
    assert "Ninguno." in texto.split("Pedidos excluidos")[1]


def test_corte_por_pais_y_anulado():
    resultado = procesar(parsear_csv(csv_texto()), {"CL": 1000, "MX": 0, "US": 2000})
    pedidos = {fila["pedido"] for fila in resultado["filas"]}
    assert "#1000" not in pedidos
    assert "#1050" not in pedidos
    assert "#1049" in pedidos
    motivos = {item["pedido"]: item["motivo"] for item in resultado["excluidos"]}
    assert "corte 1000" in motivos["#1000"]
    assert "corte 2000" in motivos["#1050"]
    assert "Quedó fuera" not in resultado["reporte"]
    assert "#1000" in resultado["reporte"]


def test_zip_con_ceros_sigue_siendo_texto():
    csv = (
        "Name,Email,Shipping Name,Shipping Address1,Shipping City,Shipping Zip,"
        "Shipping Province,Shipping Country,Shipping Phone,Shipping Company,Lineitem quantity,Lineitem name\n"
        "#2001,a@b.cl,Ana,Calle 1,Santiago,0083200,Metropolitana,Chile,56911111111,11.111.111-1,1,Camiseta Local Chile Adultos - M\n"
    )
    fila = procesar(parsear_csv(csv))["filas"][0]
    assert fila["valores"]["CODIGO POSTAL"] == "0083200"


def test_csv_con_punto_y_coma():
    csv = (
        "Name;Email;Shipping Name;Shipping Address1;Shipping City;Shipping Zip;"
        "Shipping Province;Shipping Country;Shipping Phone;Shipping Company;Lineitem quantity;Lineitem name\n"
        "#2002;b@lacabala.cl;Ana;Calle 1;Ñuñoa;7750000;Metropolitana;Chile;56911111111;11.111.111-1;1;Camiseta Local Chile Adultos - S\n"
    )
    fila = procesar(parsear_csv(csv))["filas"][0]
    assert fila["valores"]["COMUNA"] == "NUNOA"
    assert fila["valores"]["TALLA"] == "S"


def test_graphql_conserva_atributos_y_prioriza_el_envio():
    nodo = {
        "name": "#3001",
        "email": "mx@correo.mx",
        "phone": "",
        "note": "",
        "cancelledAt": None,
        "risk": {"assessments": [{"riskLevel": "HIGH"}]},
        "shippingAddress": {
            "name": "H. Matamoros Cliente",
            "company": "RFC",
            "address1": "Calle 5",
            "address2": "",
            "city": "H.Matamoros",
            "zip": "87300",
            "province": "Tamaulipas",
            "countryCodeV2": "MX",
            "phone": "8341234567",
        },
        "billingAddress": {
            "name": "Factura Chile",
            "address1": "Otra",
            "city": "Santiago",
            "countryCodeV2": "CL",
            "phone": "56900000000",
        },
        "lineItems": {
            "nodes": [
                {
                    "name": "Camiseta Local México Adultos - M",
                    "quantity": 2,
                    "customAttributes": [
                        {"key": "_Nombre", "value": "CRISTIANO RONALDO 7 [ +$1,490 ]"},
                        {"key": "_Número", "value": "7"},
                        {"key": "_tpo_add_by", "value": "easify"},
                    ],
                    "image": {"url": "https://cdn.shopify.com/s/files/1/ejemplo/mx.jpg"},
                }
            ]
        },
    }
    filas = procesar(lineas_de_pedido(nodo))["filas"]
    assert len(filas) == 2
    assert filas[0]["valores"]["COMUNA"] == "MATAMOROS"
    assert filas[0]["valores"]["RUT"] == ""
    assert filas[0]["valores"]["NOMBRE ESTAMPADO"] == "CRISTIANO RONALDO 7"
    assert filas[0]["valores"]["NUMERO ESTAMPADO"] == "7"
    assert filas[0]["valores"]["OPCIONES EXTRA"] == ""
    assert filas[0]["valores"]["TELEFONO"] == "528341234567"
    assert "riesgo" in _tipos(filas[0])
    assert filas[0]["valores"]["PRODUCTO"] == "Shirt Home Mexico Adults"


def test_patch_lleva_nombre_y_foto():
    from app.estampado import columnas_estampado

    nombre, numero, extras = columnas_estampado(
        [
            ("_Nombre", "E. Martinez [ +$1,490 ]"),
            ("_Número", "23"),
            ("_Parches", "Premier League ($4,990)"),
        ]
    )
    assert nombre == "E. Martinez"
    assert numero == "23"
    assert "$" not in extras
    texto = texto_patch(extras)
    assert texto.startswith("https://cdn.shopify.com/")
    assert "prmleague" in texto
    assert "PREMIER" not in texto
    mundial = texto_patch("Parches: Mundial 2026 (2 parches oficiales)")
    assert mundial.startswith("https://")
    assert "real_madrid_500x" in mundial
    assert "MUNDIAL" not in mundial
    campeon = texto_patch("Parches: Libertadores (Equipo Campeón)")
    otro = texto_patch("Parches: Libertadores (Equipo No Campeón)")
    assert "lalinakjsd" in campeon
    assert "ChatGPT_Image" in otro
    assert campeon != otro
    assert texto_patch("") == "-"
    assert texto_patch("Parches: Liga") == "-"
    scala = texto_patch("Parches: Premier League; scaladiscount: 1")
    assert scala.startswith("https://")
    assert "SCALA" not in scala.upper()
    assert texto_patch("scaladiscount: 0") == "-"
    vacio, _, extras_scala = columnas_estampado(
        [("_Parches", "La Liga ($4,990)"), ("_scaladiscount", "1")]
    )
    assert vacio == ""
    assert "scala" not in extras_scala.lower()
    assert extras_scala == "Parches: La Liga"


def test_excel_la_cabala():
    filas = _filas()
    libro = load_workbook(io.BytesIO(construir_excel(filas)))
    hoja = libro["Despachos"]
    assert hoja.freeze_panes == "A3"
    assert "A1:Q1" in [str(rango) for rango in hoja.merged_cells.ranges]
    assert hoja.row_dimensions[1].height == 32
    assert hoja["A1"].value.startswith("La Cábala · ")
    assert "20 líneas" in hoja["A1"].value
    assert "2 regiones corregidas" in hoja["A1"].value
    assert "2 pedidos internacionales" in hoja["A1"].value
    assert str(hoja["A1"].fill.fgColor.rgb)[-6:] == "FFF2CC"
    assert [hoja.cell(2, indice).value for indice in range(1, 18)] == COLUMNAS_EXCEL
    assert hoja.cell(2, 1).font.name == "Arial"
    assert hoja.cell(2, 1).font.bold is True
    assert str(hoja.cell(2, 1).font.color.rgb)[-6:] == "FFFFFF"
    assert str(hoja.cell(2, 1).fill.fgColor.rgb)[-6:] == "000000"
    for indice, ancho in enumerate(ANCHOS_EXCEL, start=1):
        assert hoja.column_dimensions[hoja.cell(2, indice).column_letter].width == ancho

    def rgb(celda):
        return str(celda.fill.fgColor.rgb)[-6:]

    estampada = None
    mexico = None
    for fila in range(3, hoja.max_row + 1):
        if hoja.cell(fila, 3).value == "VOZINHA":
            estampada = fila
        if hoja.cell(fila, 8).value == "José Hernández":
            mexico = fila
    assert estampada and mexico
    assert hoja.cell(estampada, 2).value == "KIT SPAIN SEASON 26/27 KIDS"
    assert hoja.cell(estampada, 4).value == "7"
    assert hoja.cell(estampada, 5).value == "-"
    assert not hoja.cell(estampada, 7).value
    assert hoja.cell(estampada, 10).number_format == "@"
    assert hoja.cell(estampada, 10).value == "56987654321"
    assert hoja.cell(estampada, 12).value == "7750000"
    assert hoja.cell(estampada, 16).value == "CHILE"
    assert str(hoja.cell(estampada, 17).value).startswith("#")
    assert rgb(hoja.cell(estampada, 14)) == "FFC7CE"
    assert str(hoja.cell(estampada, 14).font.color.rgb)[-6:] == "9C0006"
    assert hoja.cell(estampada, 1).hyperlink.target.startswith("https://")
    assert hoja.cell(estampada, 1).value.startswith("https://")
    assert rgb(hoja.cell(mexico, 1)) == "E2EFDA"
    assert rgb(hoja.cell(mexico, 14)) == "FFC7CE"
    assert hoja.cell(mexico, 16).value == "MEXICO"
    assert not hoja.cell(mexico, 11).value
    assert mexico > estampada
    assert all(rgb(hoja.cell(fila, 1)) != "E2EFDA" for fila in range(3, mexico))


def test_estado_en_memoria_si_el_disco_falla(tmp_path, monkeypatch):
    estado = Estado(tmp_path / "estado.json")

    def fallar(*_args, **_kwargs):
        raise OSError("disco lleno")

    monkeypatch.setattr(Path, "write_text", fallar)
    estado.fijar({"CL": 1500})
    assert estado.en_disco is False
    assert estado.cortes()["CL"] == 1500


def test_api_ejemplo_edicion_y_excel():
    cliente = TestClient(app)
    app.state.lote.limpiar()
    respuesta = cliente.post("/api/ejemplo")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["resumen"]["lineas"] == 20
    assert "VOZINHA" in respuesta.text
    fila = next(item for item in cuerpo["filas"] if item["valores"]["NOMBRE ESTAMPADO"] == "VOZINHA")
    editada = cliente.post(
        "/api/filas",
        json={
            "filas": [
                {
                    "id": fila["id"],
                    "valores": {**fila["valores"], "NOMBRE": "Ana Editada"},
                }
            ]
        },
    )
    assert editada.status_code == 200
    guardada = next(item for item in editada.json()["filas"] if item["id"] == fila["id"])
    assert guardada["valores"]["NOMBRE"] == "Ana Editada"
    assert guardada["region_corregida"] is True
    assert any(aviso["tipo"] == "region" for aviso in guardada["avisos"])
    excel = cliente.get("/api/excel")
    assert excel.status_code == 200
    assert ARCHIVO_EXCEL in excel.headers["content-disposition"]
    libro = load_workbook(io.BytesIO(excel.content))
    assert "Ana Editada" in [libro.active.cell(fila, 8).value for fila in range(3, libro.active.max_row + 1)]


def test_dos_csv_se_suman_al_mismo_archivo():
    cliente = TestClient(app)
    app.state.lote.limpiar()
    chile = (
        "Name,Email,Shipping Name,Shipping Address1,Shipping City,Shipping Zip,"
        "Shipping Province,Shipping Country,Shipping Phone,Shipping Company,Lineitem quantity,Lineitem name\n"
        "#4001,c@lacabala.cl,Ana,Calle 1,Santiago,8320000,Metropolitana,Chile,56911111111,11.111.111-1,1,Camiseta Local Chile Adultos - M\n"
    )
    mexico = (
        "Name,Email,Shipping Name,Shipping Address1,Shipping City,Shipping Zip,"
        "Shipping Province,Shipping Country,Shipping Phone,Lineitem quantity,Lineitem name\n"
        "#4002,d@correo.mx,Luis,Calle 2,Monterrey,64000,Nuevo León,Mexico,8181234567,1,Camiseta Visitante México Adultos - L\n"
    )
    primero = cliente.post(
        "/api/csv",
        files=[("archivos", ("orders_export_1.csv", chile.encode(), "text/csv"))],
        data={"modo": "reemplazar"},
    )
    assert primero.status_code == 200
    segundo = cliente.post(
        "/api/csv",
        files=[("archivos", ("orders_export_2.csv", mexico.encode(), "text/csv"))],
        data={"modo": "sumar"},
    )
    assert segundo.status_code == 200
    filas = segundo.json()["filas"]
    assert [fila["pedido"] for fila in filas] == ["#4001", "#4002"]
    assert filas[-1]["pais"] == "MX"
    excel = cliente.get("/api/excel")
    libro = load_workbook(io.BytesIO(excel.content))
    assert libro.active.max_row == 4
    assert str(libro.active.cell(4, 1).fill.fgColor.rgb)[-6:] == "E2EFDA"


def test_ventana_vacia_son_14_dias_de_chile():
    inicio, fin, busqueda = ventana_chile(hoy=date(2026, 12, 13))
    assert inicio == date(2026, 11, 30)
    assert fin == date(2026, 12, 13)
    assert "created_at:>='2026-11-30T03:00:00Z'" in busqueda
    assert "created_at:<'2026-12-14T03:00:00Z'" in busqueda


def test_filtrar_numeros_y_saltar_corte():
    lineas = parsear_csv(csv_texto())
    quedaron = filtrar_numeros(lineas, 1048, 1050)
    assert {linea.pedido for linea in quedaron} == {"#1048", "#1049", "#1050"}
    estado = app.state.estado
    previo = dict(estado.cortes())
    estado.memoria["cortes"] = {"CL": 4001, "MX": 0, "US": 0}
    chile = (
        "Name,Email,Shipping Name,Shipping Address1,Shipping City,Shipping Zip,"
        "Shipping Province,Shipping Country,Shipping Phone,Shipping Company,Lineitem quantity,Lineitem name\n"
        "#4001,c@lacabala.cl,Ana,Calle 1,Santiago,8320000,Metropolitana,Chile,56911111111,11.111.111-1,1,Camiseta Local Chile Adultos - M\n"
    )
    try:
        cliente = TestClient(app)
        salta = cliente.post(
            "/api/csv",
            files=[("archivos", ("a.csv", chile.encode(), "text/csv"))],
            data={"saltar": "1"},
        )
        assert salta.status_code == 200
        assert salta.json()["filas"] == []
        assert salta.json()["excluidos"][0]["pedido"] == "#4001"
        entra = cliente.post(
            "/api/csv",
            files=[("archivos", ("a.csv", chile.encode(), "text/csv"))],
            data={"saltar": "0"},
        )
        assert [fila["pedido"] for fila in entra.json()["filas"]] == ["#4001"]
    finally:
        estado.memoria["cortes"] = previo
        app.state.lote.limpiar()
