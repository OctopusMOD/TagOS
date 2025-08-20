# C:\Proyectos\TagOS\reportes\parsers\santiago_san_antonio.py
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
    '$1.234,56' -> 1234.56 ; '1,234.56' -> 1234.56 ; '1234' -> 1234.00
    """
    txt = str(s or '').strip()
    txt = txt.replace('$', '').replace(' ', '')
    cand = txt.replace('.', '').replace(',', '.')
    try:
        return Decimal(cand).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        try:
            return Decimal(txt).quantize(Decimal('0.01'))
        except Exception:
            return Decimal('0.00')


def parse_santiago_san_antonio(file_path, archivo_origen=None):
    """
    Parsea archivo de Santiago - San Antonio (SA).
    Requiere columnas: Patente, Fecha (dd-mm-YYYY), Hora, Punto_Cobro, Monto
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".xls", ".xlsx"]:
        df = pd.read_excel(file_path, dtype=str)
    elif ext == ".csv":
        df = pd.read_csv(file_path, dtype=str, sep=None, engine="python")
    else:
        raise Exception("Formato no soportado")

    requeridas = ['Patente', 'Fecha', 'Hora', 'Punto_Cobro', 'Monto']
    faltantes = set(requeridas) - set(df.columns)
    if faltantes:
        raise ValueError(f"[SA] Faltan columnas: {faltantes}. Detectadas: {list(df.columns)}")

    df = df[requeridas]

    transitos = []
    for _, row in df.iterrows():
        patente = _limpiar_patente(row.get('Patente', ''))
        fecha_raw = str(row.get('Fecha', '')).strip()
        hora_raw = str(row.get('Hora', '')).strip()
        portico = str(row.get('Punto_Cobro', '')).strip()
        monto = _parse_monto(row.get('Monto', '0'))

        # Fecha dd-mm-YYYY (o robusto con pandas)
        fecha = None
        try:
            fecha = datetime.strptime(fecha_raw, "%d-%m-%Y").date()
        except Exception:
            try:
                f = pd.to_datetime(fecha_raw, dayfirst=True, errors='coerce')
                if pd.notna(f):
                    fecha = f.date()
            except Exception:
                pass

        # Hora (puede venir como 'HH:MM' o 'HH:MM:SS' o a veces texto suelto)
        hora = None
        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                hora = datetime.strptime(hora_raw.zfill(5), fmt).time()
                break
            except Exception:
                continue

        if not patente or not fecha or not portico:
            continue

        transitos.append({
            "autopista": "SA",
            "patente": patente,
            "fecha": fecha,
            "hora": hora,
            "portico": portico,
            "monto": monto,
            "archivo_origen": archivo_origen or os.path.basename(file_path),
        })

    return transitos


def importar_archivo_santiago_san_antonio(filepath, filename):
    transitos = parse_santiago_san_antonio(filepath, archivo_origen=filename)
    nuevos = 0
    for t in transitos:
        try:
            if save_transito_unico(t):
                nuevos += 1
        except Exception as e:
            print("[SA] ERROR AL GUARDAR:", t, "->", e)
    return nuevos
