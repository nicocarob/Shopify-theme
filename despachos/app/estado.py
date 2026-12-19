from __future__ import annotations

import json
from pathlib import Path

from app.columnas import CORREO_DEFECTO


class Estado:
    def __init__(self, ruta: Path) -> None:
        self.ruta = ruta
        self.memoria = {
            "cortes": {"CL": 0, "MX": 0, "US": 0},
            "correo": CORREO_DEFECTO,
        }
        self.en_disco = False
        self._cargar()

    def _cargar(self) -> None:
        try:
            if self.ruta.exists():
                datos = json.loads(self.ruta.read_text(encoding="utf-8"))
                if isinstance(datos, dict):
                    self.memoria.update(datos)
                    self.en_disco = True
        except (OSError, json.JSONDecodeError):
            self.en_disco = False

    def guardar(self) -> None:
        try:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            self.ruta.write_text(
                json.dumps(self.memoria, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            self.en_disco = True
        except OSError:
            self.en_disco = False

    def cortes(self) -> dict[str, int]:
        guardados = self.memoria.get("cortes") or {}
        return {pais: int(guardados.get(pais) or 0) for pais in ("CL", "MX", "US")}

    def correo(self) -> str:
        return (self.memoria.get("correo") or CORREO_DEFECTO).strip() or CORREO_DEFECTO

    def fijar(self, cortes: dict | None = None, correo: str | None = None) -> None:
        actual = self.cortes()
        for pais in ("CL", "MX", "US"):
            if cortes and pais in cortes and cortes[pais] is not None and cortes[pais] != "":
                valor = int(cortes[pais])
                if valor < 0:
                    raise ValueError("El corte no puede ser negativo.")
                actual[pais] = valor
        self.memoria["cortes"] = actual
        if correo is not None:
            self.memoria["correo"] = correo.strip() or CORREO_DEFECTO
        self.guardar()
