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
    Limpia '1.234,56' o '$1,234.56' -> Decimal
    """
    txt = str(s or '').strip()
    # normalización chilena (coma decimal)
    cand = txt.replace('$', '').replace(' ', '').replace('.', '').replace(',', '.')
    try:
        return Decimal(cand).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        try:
            return Decimal(txt).quantize(Decimal('0.01'))
        except (InvalidOperation, ValueError):
            return Decimal('0.00')


def parse_ruta_maipo(file_path, archivo_origen=None):
    """
    Parsea archivo de Ruta del Maipo detectando encabezado desplazado y normalizando columnas.
    Requiere: Patente, Fecha (dd/mm/YYYY), Hora, Plaza, Importe
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".xls", ".xlsx"]:
        df_raw = pd.read_excel(file_path, dtype=str, header=None)
    elif ext == ".csv":
        df_raw = pd.read_csv(file_path, dtype=str, header=None, sep=None, engine="python")
    else:
        raise Exception("Formato no soportado")

    # buscar fila header real
    header_row_idx = None
    columnas_esperadas = ['patente', 'fecha', 'hora', 'plaza', 'importe']
    for i, row in df_raw.iterrows():
        values = [str(cell).strip().lower() for cell in row.tolist()]
        if all(col in values for col in columnas_esperadas):
            header_row_idx = i
            break

    # releer con header correcto si aplica
    if header_row_idx is not None:
        if ext in [".xls", ".xlsx"]:
            df = pd.read_excel(file_path, dtype=str, header=header_row_idx)
        else:
            df = pd.read_csv(file_path, dtype=str, header=header_row_idx, sep=None, engine="python")
    else:
        if ext in [".xls", ".xlsx"]:
            df = pd.read_excel(file_path, dtype=str)
        else:
            df = pd.read_csv(file_path, dtype=str, sep=None, engine="python")

    # normalizar nombres de columnas (capitalizar)
    df.columns = [str(col).strip().capitalize() for col in df.columns]

    requeridas = ['Patente', 'Fecha', 'Hora', 'Plaza', 'Importe']
    faltantes = set(requeridas) - set(df.columns)
    if faltantes:
        raise ValueError(f"[RM] Faltan columnas: {faltantes}. Detectadas: {list(df.columns)}")

    df = df[requeridas]

    transitos = []
    for _, row in df.iterrows():
        patente_raw = str(row.get('Patente', '')).strip()
        # saltar fila resumen
        if patente_raw.upper().startswith("TOTAL PATENTE"):
            continue

        patente = _limpiar_patente(patente_raw)
        fecha_txt = str(row.get('Fecha', '')).strip()
        hora_txt = str(row.get('Hora', '')).strip()
        portico = str(row.get('Plaza', '')).strip()
        monto = _parse_monto(row.get('Importe', '0'))

        # Fecha dd/mm/YYYY
        fecha = None
        try:
            fecha = datetime.strptime(fecha_txt, "%d/%m/%Y").date()
        except Exception:
            # último intento pandas
            try:
                f = pd.to_datetime(fecha_txt, dayfirst=True, errors='coerce')
                if pd.notna(f):
                    fecha = f.date()
            except Exception:
                pass

        # Hora HH:MM o HH:MM:SS
        hora = None
        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                hora = datetime.strptime(hora_txt.zfill(5), fmt).time()
                break
            except Exception:
                continue

        if not patente or not fecha or not portico:
            continue

        transitos.append({
            "autopista": "RM",
            "patente": patente,
            "fecha": fecha,
            "hora": hora,
            "portico": portico,
            "monto": monto,
            "archivo_origen": archivo_origen or os.path.basename(file_path),
        })

    return transitos


def importar_archivo_maipo(filepath, filename):
    """
    Guarda los tránsitos de RM evitando duplicados (fingerprint).
    """
    transitos = parse_ruta_maipo(filepath, archivo_origen=filename)
    nuevos = 0
    for t in transitos:
        try:
            if save_transito_unico(t):
                nuevos += 1
        except Exception as e:
            print("[RM] ERROR AL GUARDAR:", t, "->", e)
    return nuevos
