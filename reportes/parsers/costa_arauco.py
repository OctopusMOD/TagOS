import os
import re
from decimal import Decimal, InvalidOperation
from datetime import datetime

import pandas as pd
import tabula

from reportes.services.save_transito import save_transito_unico


def _limpiar_patente(p: str) -> str:
    return re.sub(r'[^A-Za-z0-9]', '', str(p or '')).upper()


def _parse_monto_chileno(s) -> Decimal:
    """
    Convierte string de monto chileno a Decimal:
      "$1.234,56" -> 1234.56
    """
    txt = str(s or '').strip()
    txt = txt.replace('$', '').replace(' ', '').replace('.', '').replace(',', '.')
    try:
        val = Decimal(txt)
        return val.quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return Decimal('0.00')


def parse_costa_arauco(pdf_path, archivo_origen=None):
    """
    Extrae tránsitos desde PDF con tablas (no imagen) usando Tabula.
    Requiere fila "TOTAL PATENTE : ABC123" en alguna tabla.
    """
    tablas = tabula.read_pdf(pdf_path, pages="all", multiple_tables=True, lattice=True)
    transitos = []

    for tabla in tablas:
        # normaliza nombres de columnas para búsqueda flexible
        columnas = [str(c).strip().lower() for c in tabla.columns]

        if "fecha" in columnas and "plaza" in columnas and "monto" in columnas:
            # 1) buscar patente en fila resumen
            patente_actual = None
            for _, row in tabla.iterrows():
                celda0 = row.iloc[0] if len(row) else ""
                if isinstance(celda0, str) and "total patente" in celda0.lower():
                    match = re.search(r"TOTAL\s+PATENTE\s*:\s*([A-Z0-9]+)", celda0, re.IGNORECASE)
                    if match:
                        patente_actual = _limpiar_patente(match.group(1))
                    break

            if not patente_actual:
                # No hay patente para esta tabla -> continuar con la siguiente
                continue

            # 2) recorrer filas de datos
            for _, row in tabla.iterrows():
                celda0 = row.iloc[0] if len(row) else ""
                if isinstance(celda0, str) and "total patente" in celda0.lower():
                    continue  # saltar resumen

                try:
                    fecha_raw = str(row["Fecha"]).strip()
                    plaza = str(row.get("Plaza", "")).strip()
                    sentido = str(row.get("Sentido", "")).strip()  # opcional
                    monto_raw = str(row["Monto"])
                except Exception:
                    continue

                # Fecha completa con hora: dd/mm/YYYY HH:MM:SS
                try:
                    dt = datetime.strptime(fecha_raw, "%d/%m/%Y %H:%M:%S")
                    fecha = dt.date()
                    hora = dt.time()
                except Exception:
                    # si falla, intentamos sin hora
                    try:
                        dt2 = datetime.strptime(fecha_raw, "%d/%m/%Y")
                        fecha = dt2.date()
                        hora = None
                    except Exception:
                        continue

                monto = _parse_monto_chileno(monto_raw)
                portico = f"{plaza} ({sentido})".strip()

                if not patente_actual or not fecha or not portico:
                    continue

                transitos.append({
                    "autopista": "CA",
                    "patente": patente_actual,
                    "fecha": fecha,
                    "hora": hora,
                    "portico": portico,
                    "monto": monto,
                    "archivo_origen": archivo_origen or os.path.basename(pdf_path),
                    # aportar a fingerprint si queremos: sentido
                    "sentido": sentido,
                })

    return transitos


def importar_archivo_costa_arauco(filepath, filename):
    transitos = parse_costa_arauco(filepath, archivo_origen=filename)
    nuevos = 0
    for t in transitos:
        try:
            if save_transito_unico(t):
                nuevos += 1
        except Exception as e:
            print("[CA] ERROR AL GUARDAR:", t, "->", e)
    return nuevos
