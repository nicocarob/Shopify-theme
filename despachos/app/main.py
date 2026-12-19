from __future__ import annotations

import os
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response

from app.columnas import ARCHIVO_EXCEL, CORREO_DEFECTO, TIENDA
from app.ejemplo import csv_texto
from app.estado import Estado
from app.excel_despacho import construir_excel
from app.leer_csv import decodificar, parsear_csv
from app.motor import _cerrar, aplicar_ediciones, ordenar, procesar
from app.reporte import armar_reporte, nota_amarilla
from app.shopify_api import cliente_desde_entorno, configurado, filtrar_numeros, ventana_chile

RAIZ = Path(__file__).resolve().parent.parent
ESTATICO = Path(__file__).resolve().parent / "static"


def cargar_entorno() -> None:
    ruta = RAIZ / ".env"
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


cargar_entorno()

app = FastAPI(title=f"Despachos {TIENDA}")
app.state.estado = Estado(RAIZ / "data" / "estado.json")


class Lote:
    def __init__(self) -> None:
        self.filas: list[dict] = []
        self.excluidos: list[dict] = []
        self.reporte = ""
        self.estructura: dict = {}
        self.aviso = ""

    def _cerrar_con(self, correo: str) -> None:
        self.filas = ordenar(self.filas)
        _cerrar(self.filas, correo)
        self.reporte, self.estructura = armar_reporte(self.filas, self.excluidos)

    def cargar(self, resultado: dict, sumar: bool, correo: str, aviso: str = "") -> None:
        if not sumar:
            self.filas = resultado["filas"]
            self.excluidos = resultado["excluidos"]
            self.reporte = resultado["reporte"]
            self.estructura = resultado["estructura"]
        else:
            ids = {fila["id"] for fila in self.filas}
            for fila in resultado["filas"]:
                if fila["id"] not in ids:
                    self.filas.append(fila)
                    ids.add(fila["id"])
            conocidos = {(item["pedido"], item["motivo"]) for item in self.excluidos}
            for item in resultado["excluidos"]:
                llave = (item["pedido"], item["motivo"])
                if llave not in conocidos:
                    self.excluidos.append(item)
            self._cerrar_con(correo)
        self.aviso = aviso

    def editar(self, cambios: list[dict], correo: str) -> None:
        aplicar_ediciones(self.filas, cambios)
        self._cerrar_con(correo)

    def limpiar(self) -> None:
        self.filas = []
        self.excluidos = []
        self.reporte = ""
        self.estructura = {}
        self.aviso = ""

    def payload(self) -> dict:
        return {
            "filas": self.filas,
            "excluidos": self.excluidos,
            "reporte": self.reporte,
            "estructura": self.estructura,
            "nota": nota_amarilla(self.filas),
            "aviso": self.aviso,
            "resumen": {
                "lineas": len(self.filas),
                "excluidos": len({item["pedido"] for item in self.excluidos}),
            },
        }


app.state.lote = Lote()


def _estado() -> Estado:
    return app.state.estado


def _lote() -> Lote:
    return app.state.lote


def _payload_estado() -> dict:
    estado = _estado()
    return {
        "cortes": estado.cortes(),
        "correo": estado.correo(),
        "en_disco": estado.en_disco,
        "shopify": configurado(),
        "tienda": TIENDA,
        "archivo": ARCHIVO_EXCEL,
    }


@app.get("/")
def inicio() -> FileResponse:
    return FileResponse(ESTATICO / "index.html")


@app.get("/ejemplo.csv")
def descargar_ejemplo() -> Response:
    return Response(
        content=csv_texto(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="orders_export_ejemplo.csv"'},
    )


@app.get("/api/estado")
def leer_estado() -> dict:
    return _payload_estado()


@app.get("/api/lote")
def leer_lote() -> dict:
    return _lote().payload()


@app.post("/api/cortes")
def guardar_cortes(cuerpo: dict) -> dict:
    try:
        _estado().fijar(cuerpo.get("cortes") or {}, cuerpo.get("correo"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    respuesta = _payload_estado()
    if not respuesta["en_disco"]:
        respuesta["aviso"] = "No pude escribir en el disco. El corte quedó en memoria."
    return respuesta


@app.post("/api/lote/limpiar")
def limpiar_lote() -> dict:
    _lote().limpiar()
    return _lote().payload()


def _numero(valor) -> int | None:
    if valor is None or valor == "":
        return None
    try:
        numero = int(valor)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=400, detail="El número de pedido tiene que ser entero.") from error
    if numero < 0:
        raise HTTPException(status_code=400, detail="El número de pedido no puede ser negativo.")
    return numero


def _cortes_del_lote(saltar: bool) -> dict[str, int]:
    if not saltar:
        return {"CL": 0, "MX": 0, "US": 0}
    return _estado().cortes()


def _marcar_saltar(valor) -> bool:
    if isinstance(valor, bool):
        return valor
    return str(valor).strip().lower() not in {"0", "false", "no", "off"}


def _procesar_texto(texto: str, sumar: bool) -> dict:
    lineas = parsear_csv(texto)
    if not lineas:
        raise HTTPException(status_code=400, detail="El CSV no trae pedidos.")
    resultado = procesar(lineas, _estado().cortes(), _estado().correo())
    _lote().cargar(resultado, sumar=sumar, correo=_estado().correo())
    return _lote().payload()


@app.post("/api/csv")
async def cargar_csv(
    archivos: list[UploadFile] = File(...),
    modo: str = Form("reemplazar"),
    saltar: str = Form("1"),
) -> dict:
    if not archivos or len(archivos) > 2:
        raise HTTPException(status_code=400, detail="Sube uno o dos CSV.")
    textos = []
    for archivo in archivos:
        datos = await archivo.read()
        if len(datos) > 20 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="El CSV supera 20 MB.")
        textos.append(decodificar(datos))
    lineas = []
    for texto in textos:
        lineas.extend(parsear_csv(texto))
    if not lineas:
        raise HTTPException(status_code=400, detail="El CSV no trae pedidos.")
    resultado = procesar(lineas, _cortes_del_lote(_marcar_saltar(saltar)), _estado().correo())
    _lote().cargar(resultado, sumar=modo == "sumar", correo=_estado().correo())
    return _lote().payload()


@app.post("/api/ejemplo")
def cargar_ejemplo(modo: str = "reemplazar") -> dict:
    return _procesar_texto(csv_texto(), sumar=modo == "sumar")


@app.post("/api/shopify")
def cargar_shopify(cuerpo: dict = Body(default_factory=dict)) -> dict:
    cuerpo = cuerpo or {}
    try:
        inicio, fin, busqueda = ventana_chile(str(cuerpo.get("desde") or ""), str(cuerpo.get("hasta") or ""))
        numero_desde = _numero(cuerpo.get("numero_desde"))
        numero_hasta = _numero(cuerpo.get("numero_hasta"))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    try:
        cliente = cliente_desde_entorno()
        lineas, truncado = cliente.pedidos(busqueda=busqueda)
        lineas = filtrar_numeros(lineas, numero_desde, numero_hasta)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    if not lineas:
        raise HTTPException(status_code=404, detail="No hay pedidos en ese rango.")
    resultado = procesar(lineas, _cortes_del_lote(_marcar_saltar(cuerpo.get("saltar", True))), _estado().correo())
    aviso = f"Pedidos del {inicio.strftime('%d-%m-%Y')} al {fin.strftime('%d-%m-%Y')}."
    if truncado:
        aviso += " El rango trae más de 500 pedidos; achícalo."
    _lote().cargar(resultado, sumar=False, correo=_estado().correo(), aviso=aviso)
    return _lote().payload()


@app.get("/api/estampados")
def leer_estampados() -> dict:
    try:
        cliente = cliente_desde_entorno()
        pedidos = cliente.estampados()
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    claves: dict[str, int] = {}
    for pedido in pedidos:
        for linea in pedido["lineas"]:
            for atributo in linea["atributos"]:
                clave = atributo["clave"] or "(sin clave)"
                claves[clave] = claves.get(clave, 0) + 1
    return {"pedidos": pedidos, "claves": [{"clave": clave, "veces": veces} for clave, veces in sorted(claves.items())]}


@app.post("/api/filas")
def editar_filas(cuerpo: dict) -> dict:
    _lote().editar(cuerpo.get("filas") or [], _estado().correo())
    return _lote().payload()


@app.get("/api/excel")
def descargar_excel() -> Response:
    lote = _lote()
    if not lote.filas:
        raise HTTPException(status_code=400, detail="No hay un lote para descargar.")
    datos = construir_excel(lote.filas)
    return Response(
        content=datos,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{ARCHIVO_EXCEL}"'},
    )
