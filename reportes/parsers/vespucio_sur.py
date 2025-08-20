# C:\Proyectos\TagOS\reportes\parsers\vespucio_sur.py
import os
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd

from reportes.services.save_transito import save_transito_unico


def _limpiar_patente(p: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", str(p or "")).upper()


def _parse_monto(s) -> Decimal:
    txt = str(s or '').strip()
    txt = txt.replace('$', '').replace(' ', '').replace('.', '').replace(',', '.')
    try:
        return Decimal(txt).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return Decimal('0.00')


def parse_fecha_hora(valor):
    """
    Acepta: '08-05-2025 23:57', '09-05-2025', '09-05-2025 0:01'
    Retorna (fecha: date|None, hora: time|None)
    """
    valor = str(valor).strip()
    fecha = None
    hora = None

    if " " in valor:
        partes = valor.split(" ")
        fecha_txt = partes[0]
        hora_txt = partes[1]
        # Fecha
        try:
            fecha = datetime.strptime(fecha_txt, "%d-%m-%Y").date()
        except Exception:
            # intento con pandas
            try:
                f = pd.to_datetime(fecha_txt, dayfirst=True, errors='coerce')
                if pd.notna(f):
                    fecha = f.date()
            except Exception:
                fecha = None
        # Hora: soporta HH:MM o H:MM
        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                hora = datetime.strptime(hora_txt.zfill(5), fmt).time()
                break
            except Exception:
                continue
    else:
        # Solo fecha
        try:
            fecha = datetime.strptime(valor, "%d-%m-%Y").date()
        except Exception:
            try:
                f = pd.to_datetime(valor, dayfirst=True, errors='coerce')
                if pd.notna(f):
                    fecha = f.date()
            except Exception:
                fecha = None
        hora = None
    return fecha, hora


def parse_vespucio_sur(file_path, archivo_origen=None):
    """
    Parsea archivo de Vespucio Sur (VS).
    Requiere columnas: Patente, FechaHora, Portico, Importe
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".xls", ".xlsx"]:
        df = pd.read_excel(file_path, dtype=str)
    elif ext == ".csv":
        df = pd.read_csv(file_path, dtype=str, sep=None, engine="python")
    else:
        raise Exception("Formato no soportado")

    columnas = ['Patente', 'FechaHora', 'Portico', 'Importe']
    faltantes = set(columnas) - set(df.columns)
    if faltantes:
        raise ValueError(f"[VS] Faltan columnas: {faltantes}. Detectadas: {list(df.columns)}")

    df = df[columnas]

    transitos = []
    for _, row in df.iterrows():
        patente = _limpiar_patente(row.get('Patente', ''))
        fecha_hora_raw = str(row.get('FechaHora', '')).strip()
        fecha, hora = parse_fecha_hora(fecha_hora_raw)
        portico = str(row.get('Portico', '')).strip()
        monto = _parse_monto(row.get('Importe', '0'))

        if fecha is not None and patente and portico:
            transitos.append({
                "autopista": "VS",
                "patente": patente,
                "fecha": fecha,
                "hora": hora,  # puede ser None
                "portico": portico,
                "monto": monto,
                "archivo_origen": archivo_origen or os.path.basename(file_path),
            })

    return transitos


def importar_archivo_vespucio_sur(filepath, filename):
    transitos = parse_vespucio_sur(filepath, archivo_origen=filename)
    nuevos = 0
    for t in transitos:
        try:
            if save_transito_unico(t):
                nuevos += 1
        except Exception as e:
            print("[VS] ERROR AL GUARDAR:", t, "->", e)
    return nuevos
