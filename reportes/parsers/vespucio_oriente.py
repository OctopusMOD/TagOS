import os
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd

from reportes.services.save_transito import save_transito_unico


def _limpiar_patente(p: str) -> str:
    return re.sub(r'[^\w\d]', '', str(p or '').replace("·", "").replace(".", "").replace("-", "").replace(" ", "")).upper()


def _parse_monto(s) -> Decimal:
    txt = str(s or '').strip()
    txt = txt.replace('$', '').replace(' ', '')
    # Quita separadores de miles y normaliza decimal
    txt = txt.replace('.', '').replace(',', '.')
    try:
        return Decimal(txt).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        # último intento directo
        try:
            return Decimal(str(s)).quantize(Decimal('0.01'))
        except Exception:
            return Decimal('0.00')


def parse_vespucio_oriente(file_path, archivo_origen=None):
    """
    VO: columnas típicas
      Patente, Fecha Entrada (YYYY-mm-dd HH:MM:SS), Portico Entrada, Tarifa
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".xls", ".xlsx"]:
        df = pd.read_excel(file_path, dtype=str)
    elif ext == ".csv":
        df = pd.read_csv(file_path, dtype=str, sep=None, engine="python")
    else:
        raise Exception("Formato no soportado")

    requeridas = {'Patente', 'Fecha Entrada', 'Portico Entrada', 'Tarifa'}
    faltantes = requeridas - set(df.columns)
    if faltantes:
        raise ValueError(f"[VO] Faltan columnas: {faltantes}. Detectadas: {list(df.columns)}")

    transitos = []
    for _, row in df.iterrows():
        patente = _limpiar_patente(row.get('Patente', ''))

        fecha_hora_entrada = str(row.get('Fecha Entrada', '')).strip()
        fecha = None
        hora = None
        try:
            dt = datetime.strptime(fecha_hora_entrada, "%Y-%m-%d %H:%M:%S")
            fecha = dt.date()
            hora = dt.time()
        except Exception:
            # intenta con pandas por si cambia el formato
            try:
                dtp = pd.to_datetime(fecha_hora_entrada, errors='coerce')
                if pd.notna(dtp):
                    fecha = dtp.date()
                    hora = dtp.time()
            except Exception:
                pass

        portico = str(row.get('Portico Entrada', '')).strip()
        monto = _parse_monto(row.get('Tarifa', '0'))

        if patente and fecha and portico:
            transitos.append({
                "autopista": "VO",
                "patente": patente,
                "fecha": fecha,
                "hora": hora,  # puede ser None si no parsea
                "portico": portico,
                "monto": monto,
                "archivo_origen": archivo_origen or os.path.basename(file_path),
            })

    return transitos


def importar_archivo_vespucio_oriente(filepath, filename):
    transitos = parse_vespucio_oriente(filepath, archivo_origen=filename)
    nuevos = 0
    for t in transitos:
        try:
            if save_transito_unico(t):
                nuevos += 1
        except Exception as e:
            print("[VO] ERROR AL GUARDAR:", t, "->", e)
    return nuevos
