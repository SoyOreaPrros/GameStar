"""Exportación de reportes a CSV (se abre en Excel, LibreOffice o Google Sheets).

Está separado de la interfaz para poder probarlo (RNF06)."""

from __future__ import annotations

import csv
from pathlib import Path


def exportar_csv(reporte: dict, carpeta: Path) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = reporte["fechaGeneracion"].replace("-", "").replace(":", "").replace(" ", "_")
    ruta = carpeta / f"reporte_{reporte['tipo'].lower()}_{reporte['idReporte']:04d}_{marca}.csv"
    # utf-8-sig: Excel en Windows reconoce los acentos.
    with ruta.open("w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.writer(f)
        escritor.writerow([f"GameStar · Reporte de {reporte['tipo'].lower()}"])
        escritor.writerow([f"Generado {reporte['fechaGeneracion']} por {reporte['solicitadoPor']}",
                           reporte.get("filtros", "")])
        escritor.writerow([])
        for titulo, valor in reporte["resumen"]:
            escritor.writerow([titulo, valor])
        escritor.writerow([])
        escritor.writerow(reporte["columnas"])
        escritor.writerows(reporte["filas"])
    return ruta
