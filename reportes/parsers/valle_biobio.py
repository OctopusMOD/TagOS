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


def parse_fecha_hora(fecha_hora_raw):
    fecha_hora_raw = str(fecha_hora_raw).strip()
    formatos = [
        "%d-%m-%Y %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S.%f",
        "%d-%m-%Y %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%Y-%m-%d %H:%M",
        "%d-%m-%Y",
        "%Y-%m-%d",
    ]
    for fmt in formatos:
        try:
            dt = datetime.strptime(fecha_hora_raw, fmt)
            if dt is not None:
                dt = dt.replace(microsecond=0)
            return dt
        except Exception:
            continue
    # último intento con pandas (acepta casi todo)
    try:
        dtp = pd.to_datetime(fecha_hora_raw, dayfirst=True, errors='coerce')
        if pd.notna(dtp):
            return dtp.to_pydatetime().replace(microsecond=0)
    except Exception:
        pass
    return None


def parse_valle_biobio(file_path, archivo_origen=None):
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".xls", ".xlsx"]:
        df = pd.read_excel(file_path, dtype=str)
    elif ext == ".csv":
        df = pd.read_csv(file_path, dtype=str, sep=None, engine="python")
    else:
        raise Exception("Formato no soportado")

    # Normaliza nombres (quita acentos y espacios comunes rotos)
    df.columns = [
        c.replace("í", "i").replace("Ã", "i").replace("á", "a").replace("é", "e")
         .replace("ó", "o").replace("ú", "u").strip()
        for c in df.columns
    ]
    columnas_map = {
        'Patente': None,
        'Fecha Tránsito': None,
        'ViaPeaje': None,
        'Importe': None
    }
    for c in df.columns:
        cl = c.lower()
        if "patente" in cl:
            columnas_map['Patente'] = c
        if "fecha" in cl:
            columnas_map['Fecha Tránsito'] = c
        if "via" in cl:
            columnas_map['ViaPeaje'] = c
        if "importe" in cl or "monto" in cl or "valor" in cl:
            columnas_map['Importe'] = c

    columnas = list(columnas_map.values())
    if None in columnas:
        raise Exception(f"[VB] Columnas no encontradas correctamente: {columnas_map}")
    df = df[columnas]
    df.columns = ['Patente', 'Fecha Tránsito', 'ViaPeaje', 'Importe']

    transitos = []
    for _, row in df.iterrows():
        patente = _limpiar_patente(row['Patente'])
        fecha_hora_raw = str(row['Fecha Tránsito']).strip()
        fecha_obj = parse_fecha_hora(fecha_hora_raw)
        if not fecha_obj:
            print("[VB] NO SE PUDO PARSEAR FECHA/HORA:", fecha_hora_raw)
            continue

        fecha = fecha_obj.date()
        hora = fecha_obj.time() if len(fecha_hora_raw.split()) > 1 else None
        portico = str(row['ViaPeaje']).strip()
        monto = _parse_monto(row['Importe'])

        if not patente or not fecha or not portico:
            continue

        transitos.append({
            "autopista": "VB",
            "patente": patente,
            "fecha": fecha,
            "hora": hora,
            "portico": portico,
            "monto": monto,
            "archivo_origen": archivo_origen or os.path.basename(file_path),
        })

    return transitos


def importar_archivo_valle_biobio(filepath, filename):
    transitos = parse_valle_biobio(filepath, archivo_origen=filename)
    nuevos = 0
    for t in transitos:
        try:
            if save_transito_unico(t):
                nuevos += 1
        except Exception as e:
            print("[VB] ERROR AL GUARDAR:", t, "->", e)
    return nuevos
