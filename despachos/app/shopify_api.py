from __future__ import annotations

import os
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from app.modelos import Direccion, Linea
from app.texto import numero_pedido

ZONA_CHILE = ZoneInfo("America/Santiago")

CONSULTA = """
query Pedidos($cursor: String, $busqueda: String) {
  orders(first: 50, after: $cursor, sortKey: CREATED_AT, reverse: true, query: $busqueda) {
    pageInfo { hasNextPage endCursor }
    nodes {
      name
      email
      phone
      note
      cancelledAt
      customAttributes { key value }
      risk { assessments { riskLevel } }
      shippingAddress {
        name company address1 address2 city zip province country countryCodeV2 phone
      }
      billingAddress {
        name company address1 address2 city zip province country countryCodeV2 phone
      }
      lineItems(first: 50) {
        nodes {
          name
          quantity
          customAttributes { key value }
          image { url }
          variant { image { url } }
          product { featuredImage { url } }
        }
      }
    }
  }
}
"""

CONSULTA_SIMPLE = """
query Pedidos($cursor: String, $busqueda: String) {
  orders(first: 50, after: $cursor, sortKey: CREATED_AT, reverse: true, query: $busqueda) {
    pageInfo { hasNextPage endCursor }
    nodes {
      name
      email
      phone
      note
      cancelledAt
      shippingAddress {
        name company address1 address2 city zip province country phone
      }
      billingAddress {
        name company address1 address2 city zip province country phone
      }
      lineItems(first: 50) {
        nodes {
          name
          quantity
          customAttributes { key value }
        }
      }
    }
  }
}
"""

SONDEO = """
query Estampados {
  orders(first: 20, sortKey: CREATED_AT, reverse: true) {
    nodes {
      name
      lineItems(first: 30) {
        nodes {
          name
          customAttributes { key value }
          image { url }
          variant { image { url } }
          product { featuredImage { url } }
        }
      }
    }
  }
}
"""


def _fecha(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError as error:
        raise ValueError("La fecha tiene que ir como aaaa-mm-dd.") from error


def ventana_chile(desde: str = "", hasta: str = "", hoy: date | None = None) -> tuple[date, date, str]:
    """Si no hay fechas, usa los últimos 14 días en hora de Chile."""
    hoy = hoy or datetime.now(ZONA_CHILE).date()
    inicio = _fecha(desde) if desde else None
    fin = _fecha(hasta) if hasta else None
    if inicio is None and fin is None:
        fin = hoy
        inicio = hoy - timedelta(days=13)
    elif inicio is None:
        inicio = fin - timedelta(days=13)
    elif fin is None:
        fin = hoy
    if fin < inicio:
        raise ValueError("La fecha hasta es anterior a la fecha desde.")
    abre = datetime.combine(inicio, datetime.min.time(), tzinfo=ZONA_CHILE)
    cierra = datetime.combine(fin + timedelta(days=1), datetime.min.time(), tzinfo=ZONA_CHILE)
    formato = "%Y-%m-%dT%H:%M:%SZ"
    busqueda = (
        "status:any -status:cancelled "
        f"created_at:>='{abre.astimezone(timezone.utc).strftime(formato)}' "
        f"created_at:<'{cierra.astimezone(timezone.utc).strftime(formato)}'"
    )
    return inicio, fin, busqueda


def filtrar_numeros(lineas: list, desde: int | None, hasta: int | None) -> list:
    if desde is None and hasta is None:
        return lineas
    if desde is not None and hasta is not None and hasta < desde:
        raise ValueError("El número hasta es menor que el número desde.")
    salida = []
    for linea in lineas:
        numero = numero_pedido(linea.pedido)
        if desde is not None and numero < desde:
            continue
        if hasta is not None and numero > hasta:
            continue
        salida.append(linea)
    return salida


def credenciales() -> tuple[str, str, str, str]:
    dominio = os.environ.get("SHOPIFY_STORE_DOMAIN", "").strip()
    dominio = dominio.replace("https://", "").replace("http://", "").strip("/")
    return (
        dominio,
        os.environ.get("SHOPIFY_CLIENT_ID", "").strip(),
        os.environ.get("SHOPIFY_CLIENT_SECRET", "").strip(),
        os.environ.get("SHOPIFY_API_VERSION", "2026-10").strip() or "2026-10",
    )


def configurado() -> bool:
    dominio, cliente, secreto, _version = credenciales()
    return bool(dominio and cliente and secreto)


def _pares(atributos) -> list[tuple[str, str]]:
    pares = []
    for atributo in atributos or []:
        if not isinstance(atributo, dict):
            continue
        pares.append((str(atributo.get("key") or ""), str(atributo.get("value") or "")))
    return pares


def _direccion(datos: dict | None) -> Direccion:
    if not datos:
        return Direccion()
    pais = datos.get("countryCodeV2") or datos.get("country") or ""
    return Direccion(
        name=datos.get("name") or "",
        company=datos.get("company") or "",
        address1=datos.get("address1") or "",
        address2=datos.get("address2") or "",
        city=datos.get("city") or "",
        zip="" if datos.get("zip") is None else str(datos.get("zip")),
        province=datos.get("province") or "",
        country=pais or "",
        phone=datos.get("phone") or "",
    )


def _riesgo(risk: dict | None) -> str:
    niveles = [((item or {}).get("riskLevel") or "").upper() for item in (risk or {}).get("assessments") or []]
    if "HIGH" in niveles:
        return "High"
    if "MEDIUM" in niveles:
        return "Medium"
    return ""


def _imagen(item: dict) -> str:
    variante = item.get("variant") or {}
    producto = item.get("product") or {}
    return (
        (item.get("image") or {}).get("url")
        or (variante.get("image") or {}).get("url")
        or (producto.get("featuredImage") or {}).get("url")
        or ""
    )


def lineas_de_pedido(nodo: dict) -> list[Linea]:
    envio = _direccion(nodo.get("shippingAddress"))
    factura = _direccion(nodo.get("billingAddress"))
    atributos_pedido = _pares(nodo.get("customAttributes"))
    items = ((nodo.get("lineItems") or {}).get("nodes")) or []
    lineas = []
    for indice, item in enumerate(items):
        props = _pares(item.get("customAttributes")) or atributos_pedido
        lineas.append(
            Linea(
                pedido=nodo.get("name") or "",
                email=nodo.get("email") or "",
                phone=nodo.get("phone") or "",
                note=nodo.get("note") or "",
                risk=_riesgo(nodo.get("risk")),
                cancelled=bool(nodo.get("cancelledAt")),
                imagen=_imagen(item),
                producto=item.get("name") or "",
                cantidad=str(item.get("quantity") if item.get("quantity") is not None else 1),
                props=props,
                ship=envio,
                bill=factura,
                orden_linea=indice,
                n_lineas=len(items) or 1,
            )
        )
    return lineas


class ClienteShopify:
    def __init__(self, dominio: str, client_id: str, client_secret: str, version: str) -> None:
        self.dominio = dominio
        self.client_id = client_id
        self.client_secret = client_secret
        self.version = version
        self._token = ""
        self._expira = 0.0

    def _token_actual(self) -> str:
        if self._token and time.time() < self._expira:
            return self._token
        respuesta = httpx.post(
            f"https://{self.dominio}/admin/oauth/access_token",
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=30,
        )
        codigo_error = ""
        try:
            cuerpo = respuesta.json()
        except Exception:
            cuerpo = {}
        if respuesta.status_code >= 400 or not cuerpo.get("access_token"):
            codigo_error = str(cuerpo.get("error") or respuesta.status_code)
            raise RuntimeError(f"Shopify no entregó el token ({codigo_error}).")
        self._token = str(cuerpo["access_token"])
        segundos = int(cuerpo.get("expires_in") or 86400)
        self._expira = time.time() + max(60, segundos - 300)
        return self._token

    def graphql(self, consulta: str, variables: dict | None = None) -> dict:
        ultimo = ""
        for intento in (1, 2):
            token = self._token_actual()
            respuesta = httpx.post(
                f"https://{self.dominio}/admin/api/{self.version}/graphql.json",
                headers={
                    "X-Shopify-Access-Token": token,
                    "Content-Type": "application/json",
                },
                json={"query": consulta, "variables": variables or {}},
                timeout=40,
            )
            if respuesta.status_code == 401 and intento == 1:
                self._token = ""
                self._expira = 0
                continue
            if respuesta.status_code >= 400:
                raise RuntimeError(f"Shopify respondió HTTP {respuesta.status_code}.")
            datos = respuesta.json()
            if datos.get("errors"):
                ultimo = "; ".join(str(error.get("message") or "") for error in datos["errors"])[:300]
                raise RuntimeError(f"Shopify rechazó la consulta: {ultimo}")
            return datos.get("data") or {}
        raise RuntimeError(ultimo or "Shopify no autorizó la consulta.")

    def _pagina(self, cursor: str | None, busqueda: str) -> dict:
        variables = {"cursor": cursor, "busqueda": busqueda}
        try:
            datos = self.graphql(CONSULTA, variables)
        except RuntimeError as error:
            if "consulta" not in str(error):
                raise
            datos = self.graphql(CONSULTA_SIMPLE, variables)
        return (datos.get("orders") or {})

    def pedidos(self, limite: int = 500, busqueda: str | None = None) -> tuple[list[Linea], bool]:
        busqueda = busqueda or "status:any -status:cancelled"
        cursor = None
        nodos = []
        truncado = False
        while len(nodos) < limite:
            pagina = self._pagina(cursor, busqueda)
            nodos.extend(pagina.get("nodes") or [])
            info = pagina.get("pageInfo") or {}
            if not info.get("hasNextPage") or not info.get("endCursor"):
                break
            cursor = info["endCursor"]
        if len(nodos) > limite:
            nodos = nodos[:limite]
            truncado = True
        elif cursor and len(nodos) >= limite:
            truncado = True
        lineas: list[Linea] = []
        for nodo in nodos:
            lineas.extend(lineas_de_pedido(nodo))
        return lineas, truncado

    def estampados(self) -> list[dict]:
        try:
            datos = self.graphql(SONDEO)
        except RuntimeError:
            datos = self.graphql(
                """
                query Estampados {
                  orders(first: 20, sortKey: CREATED_AT, reverse: true) {
                    nodes {
                      name
                      lineItems(first: 30) {
                        nodes { name customAttributes { key value } }
                      }
                    }
                  }
                }
                """
            )
        salida = []
        for nodo in (datos.get("orders") or {}).get("nodes") or []:
            lineas = []
            for item in ((nodo.get("lineItems") or {}).get("nodes") or []):
                lineas.append(
                    {
                        "producto": item.get("name") or "",
                        "imagen": _imagen(item),
                        "atributos": [
                            {"clave": clave, "valor": valor}
                            for clave, valor in _pares(item.get("customAttributes"))
                        ],
                    }
                )
            salida.append({"pedido": nodo.get("name") or "", "lineas": lineas})
        return salida


def cliente_desde_entorno() -> ClienteShopify:
    dominio, client_id, secreto, version = credenciales()
    if not (dominio and client_id and secreto):
        raise RuntimeError(
            "Faltan SHOPIFY_STORE_DOMAIN, SHOPIFY_CLIENT_ID o SHOPIFY_CLIENT_SECRET en el entorno."
        )
    return ClienteShopify(dominio, client_id, secreto, version)
