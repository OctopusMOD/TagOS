# C:\Proyectos\TagOS\reportes\parsers\ruta_sur.py
import os
import re
from decimal import Decimal, InvalidOperation
from datetime import datetime

import pandas as pd
from dateutil import parser as dateutil_parser

from reportes.services.save_transito import save_transito_unico


def _limpiar_patente(p: str) -> str:
    return re.sub(r'[^A-Za-z0-9]', '', str(p or '')).upper()


def _parse_monto(monto_str) -> Decimal:
    """
    Limpia montos con $ / miles / comas y retorna Decimal(2).
    Acepta variantes tipo '$1.234,56' o '1,234.56' o '1234'
    """
    if pd.isnull(monto_str):
        return Decimal('0.00')
    s = str(monto_str).strip()
    s = s.replace('$', '').replace(' ', '')
    # normaliza coma decimal chilena
    s_norm = s.replace('.', '').replace(',', '.')
    try:
        return Decimal(s_norm).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        # intento directo (por si ya venía bien)
        try:
            return Decimal(s).quantize(Decimal('0.01'))
        except Exception:
            return Decimal('0.00')


def _normalizar_columna(col: str) -> str:
    import unicodedata
    col = (col or '').strip().lower().replace(' ', '')
    col = ''.join(c for c in unicodedata.normalize('NFD', col) if unicodedata.category(c) != 'Mn')
    return col


def importar_archivo_ruta_sur(filepath, archivo_origen):
    """
    Procesa Excel con múltiples hojas para Ruta Sur Chillán-Collipolli (RC).
    Requiere columnas (normalizadas): patente, fecha, hora, puntodecobro, monto
    Inserta de manera idempotente (sin duplicados) usando fingerprint.
    Retorna cantidad de NUEVOS registros.
    """
    esperadas = {'patente', 'fecha', 'hora', 'puntodecobro', 'monto'}

    xls = pd.ExcelFile(filepath)
    hojas_procesadas = 0
    filas_importadas = 0
    errores_fecha = 0
    errores_hora = 0
    hojas_sin_columnas = []

    for sheet in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet, dtype=str)
        columnas_original = list(df.columns)
        columnas_normalizadas = [_normalizar_columna(c) for c in columnas_original]
        col_map = {_normalizar_columna(c): c for c in columnas_original}

        if not esperadas.issubset(set(columnas_normalizadas)):
            hojas_sin_columnas.append((sheet, columnas_original))
            continue

        hojas_procesadas += 1

        for idx, row in df.iterrows():
            try:
                patente = _limpiar_patente(row.get(col_map['patente'], ''))
                fecha_txt = str(row.get(col_map['fecha'], '')).strip()
                hora_txt = str(row.get(col_map['hora'], '')).strip()
                portico = str(row.get(col_map['puntodecobro'], '')).strip()
                monto = _parse_monto(row.get(col_map['monto'], '0'))

                # Fecha robusta: admite dd/mm/yyyy, yyyy-mm-dd, dd-mm-yyyy, etc.
                fecha_dt = None
                try:
                    if '/' in fecha_txt:
                        fecha_dt = datetime.strptime(fecha_txt.split()[0], '%d/%m/%Y').date()
                    elif '-' in fecha_txt:
                        # intenta YYYY-MM-DD, si no, DD-MM-YYYY
                        try:
                            fecha_dt = datetime.strptime(fecha_txt.split()[0], '%Y-%m-%d').date()
                        except Exception:
                            fecha_dt = datetime.strptime(fecha_txt.split()[0], '%d-%m-%Y').date()
                    else:
                        fecha_dt = dateutil_parser.parse(fecha_txt).date()
                except Exception:
                    errores_fecha += 1
                    continue

                # Hora robusta (puede ser None si ilegible)
                hora_tm = None
                for fmt in ('%H:%M:%S', '%H:%M'):
                    try:
                        hora_tm = pd.to_datetime(hora_txt, format=fmt, errors='coerce').time()
                        if hora_tm is not None:
                            break
                    except Exception:
                        continue
                if hora_tm is None and hora_txt:
                    errores_hora += 1

                if not patente or not fecha_dt or not portico:
                    continue

                data = {
                    "autopista": "RC",
                    "patente": patente,
                    "fecha": fecha_dt,
                    "hora": hora_tm,  # puede ser None
                    "portico": portico,
                    "monto": monto,
                    "archivo_origen": archivo_origen or os.path.basename(filepath),
                }

                if save_transito_unico(data):
                    filas_importadas += 1

            except Exception as e:
                print(f"[RC][Fila {idx}] Error importando: {e} | Datos: {row}")

    print(f"\n[RC] Resumen:")
    print(f"  Hojas procesadas: {hojas_procesadas}")
    print(f"  Filas NUEVAS importadas: {filas_importadas}")
    print(f"  Filas con error de fecha: {errores_fecha}")
    print(f"  Filas con hora inválida (dejadas como None): {errores_hora}")
    if hojas_sin_columnas:
        print("  Hojas ignoradas (sin columnas requeridas):")
        for sheet, cols in hojas_sin_columnas:
            print(f"   - {sheet}: columnas={cols}")

    if hojas_procesadas == 0:
        raise ValueError(f"[RC] Ninguna hoja contiene las columnas requeridas: {esperadas}")

    print("[RC] Fin de procesamiento Ruta Sur.\n")
    return filas_importadas
