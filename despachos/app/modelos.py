from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Direccion:
    name: str = ""
    company: str = ""
    address1: str = ""
    address2: str = ""
    city: str = ""
    zip: str = ""
    province: str = ""
    country: str = ""
    phone: str = ""


@dataclass
class Linea:
    pedido: str
    email: str = ""
    phone: str = ""
    note: str = ""
    risk: str = ""
    cancelled: bool = False
    imagen: str = ""
    producto: str = ""
    cantidad: str = "1"
    props: list[tuple[str, str]] = field(default_factory=list)
    ship: Direccion = field(default_factory=Direccion)
    bill: Direccion = field(default_factory=Direccion)
    orden_linea: int = 0
    n_lineas: int = 1
    metodo: str = ""
