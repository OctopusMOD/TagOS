# C:\Proyectos\TagOS\reportes\parsers\vespucio_norte.py

import os
import re
from decimal import Decimal, InvalidOperation

import chardet
import pandas as pd

from reportes.services.save_transito import save_transito_unico

# === OJO: usa el mismo código que tengas en Transito.AUTOPISTAS ===
# Si tu modelo usa 'VN' (no 'AVN'), cambia a "VN" aquí.
AUTOPISTA_CODE = "AVN"


def _leer_csv_robusto(filepath: str) -> pd.DataFrame:
    """Lee CSV detectando codificación y usando ';' como separador (típico AVN)."""
    with open(filepath, 'rb') as f:
        rawdata = f.read(100000)
        encoding_detected = chardet.detect(rawdata).get('encoding') or 'utf-8'
    return pd.read_csv(filepath, dtype=str, encoding=encoding_detected, sep=';')


def _limpiar_patente(p: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", str(p or "")).upper()


def _parse_monto(s) -> Decimal:
    txt = str(s or '').strip()
    # quita $ y miles, cambia coma decimal a punto
    txt = txt.replace('$', '').replace(' ', '').replace('.', '').replace(',', '.')
    try:
        return Decimal(txt).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return Decimal('0.00')


def importar_archivo_vespucio_norte(filepath: str, archivo_origen: str) -> int:
    """
    Formato esperado (mínimo):
      Patente | Fecha (dd-mm-yyyy) | Hora (HH:MM[:SS]) | Portico | Valor
    Se ignoran columnas extra (Sentido, TipoDia, etc.).
    """
    # Carga CSV/Excel
    if filepath.lower().endswith('.csv'):
        df = _leer_csv_robusto(filepath)
    else:
        df = pd.read_excel(filepath, dtype=str)

    # Validación mínima
    requeridas = {'Patente', 'Fecha', 'Hora', 'Portico', 'Valor'}
    faltantes = requeridas - set(df.columns)
    if faltantes:
        raise ValueError(f"[AVN] Faltan columnas: {faltantes}. Detectadas: {list(df.columns)}")

    nuevos = 0
    for _, row in df.iterrows():
        try:
            patente = _limpiar_patente(row.get('Patente', ''))

            # Fecha (dd-mm-yyyy o dd/mm/yyyy)
            fecha_raw = str(row.get('Fecha', '')).strip().replace('/', '-')
            fecha_val = pd.to_datetime(fecha_raw, dayfirst=True, errors='coerce')
            fecha = None if pd.isna(fecha_val) else fecha_val.date()

            # Hora (HH:MM:SS o HH:MM)
            hora_raw = str(row.get('Hora', '')).strip()
            hora_val = pd.to_datetime(hora_raw, format='%H:%M:%S', errors='coerce')
            if pd.isna(hora_val):
                hora_val = pd.to_datetime(hora_raw, format='%H:%M', errors='coerce')
            hora = None if pd.isna(hora_val) else hora_val.time()

            portico = str(row.get('Portico', '') or '').strip()
            monto = _parse_monto(row.get('Valor', '0'))

            # Requisitos para guardar
            if not patente or not fecha or not portico:
                continue

            data = {
                "autopista": AUTOPISTA_CODE,
                "patente": patente,
                "fecha": fecha,
                "hora": hora,                 # puede ser None (tu modelo lo permite)
                "portico": portico,
                "monto": monto,
                "archivo_origen": archivo_origen,
            }

            if save_transito_unico(data):
                nuevos += 1

        except Exception as e:
            print(f"[AVN] Error importando fila: {row} -> {e}")

    return nuevos
