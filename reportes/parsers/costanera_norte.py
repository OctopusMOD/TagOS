import os
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd

from reportes.services.save_transito import save_transito_unico


def _limpiar_patente(p: str) -> str:
    return re.sub(r'[^A-Za-z0-9]', '', str(p or '')).upper()


def _parse_monto(s) -> Decimal:
    """
    Acepta "1.234,56" o "1234.56" indistinto: convierte a Decimal.
    """
    txt = str(s or '').strip()
    # Intento 1: estilo CL (punto miles, coma decimal)
    cand = txt.replace('$', '').replace(' ', '').replace('.', '').replace(',', '.')
    try:
        return Decimal(cand).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        pass
    # Intento 2: ya venía en punto decimal
    try:
        return Decimal(txt).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return Decimal('0.00')


def parse_costanera_norte(file_path, archivo_origen=None):
    """
    Parsea archivo de Costanera Norte y retorna una lista de dicts.
    Columnas requeridas: Patente, FechaHora (dd-mm-YYYY HH:MM), Portico, Importe
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".xls", ".xlsx"]:
        df = pd.read_excel(file_path, dtype=str)
    elif ext == ".csv":
        df = pd.read_csv(file_path, dtype=str, sep=None, engine="python")
    else:
        raise Exception("Formato no soportado")

    requeridas = ['Patente', 'FechaHora', 'Portico', 'Importe']
    faltantes = set(requeridas) - set(df.columns)
    if faltantes:
        raise ValueError(f"[CN] Faltan columnas: {faltantes}. Detectadas: {list(df.columns)}")

    df = df[requeridas]

    transitos = []
    for _, row in df.iterrows():
        patente = _limpiar_patente(row.get('Patente', ''))
        fecha_hora_raw = str(row.get('FechaHora', '')).strip()
        portico = str(row.get('Portico', '')).strip()
        monto = _parse_monto(row.get('Importe', '0'))

        # Fecha y hora: dd-mm-YYYY HH:MM
        fecha = None
        hora = None
        try:
            dt = datetime.strptime(fecha_hora_raw, "%d-%m-%Y %H:%M")
            fecha = dt.date()
            hora = dt.time()
        except Exception:
            # último intento: pandas parser
            try:
                dt2 = pd.to_datetime(fecha_hora_raw, dayfirst=True, errors='coerce')
                if pd.notna(dt2):
                    fecha = dt2.date()
                    hora = dt2.time()
            except Exception:
                pass

        if not patente or not fecha or not portico:
            continue

        transitos.append({
            "autopista": "CN",
            "patente": patente,
            "fecha": fecha,
            "hora": hora,
            "portico": portico,
            "monto": monto,
            "archivo_origen": archivo_origen or os.path.basename(file_path),
        })

    return transitos


def importar_archivo_costanera_norte(filepath, filename):
    transitos = parse_costanera_norte(filepath, archivo_origen=filename)
    nuevos = 0
    for t in transitos:
        try:
            if save_transito_unico(t):
                nuevos += 1
        except Exception as e:
            print("[CN] ERROR AL GUARDAR:", t, "->", e)
    return nuevos
