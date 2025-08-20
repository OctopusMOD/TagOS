# C:\Proyectos\TagOS\reportes\parsers\survias.py
import os
from decimal import Decimal, InvalidOperation
import pandas as pd

from reportes.services.save_transito import save_transito_unico


def _parse_monto(monto_str) -> Decimal:
    if pd.isnull(monto_str):
        return Decimal('0.00')
    s = str(monto_str).replace('$', '').replace('.', '').replace(',', '').strip()
    try:
        return Decimal(s).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return Decimal('0.00')


def _normalizar_columna(col: str) -> str:
    import unicodedata
    col = (col or '').strip().lower().replace(" ", "")
    col = ''.join(c for c in unicodedata.normalize('NFD', col) if unicodedata.category(c) != 'Mn')
    return col


def importar_archivo_survias(filepath, archivo_origen):
    """
    Procesa Excel (posibles múltiples hojas) para Survias Maule (SV).
    Requiere columnas normalizadas: patente, fecha, hora, puntocobro, monto
    Inserta de manera idempotente (sin duplicados) usando fingerprint.
    Retorna cantidad de NUEVOS registros.
    """
    esperadas = {'patente', 'fecha', 'hora', 'puntocobro', 'monto'}
    hojas_procesadas = 0
    filas_importadas = 0
    errores_fecha = 0
    errores_hora = 0
    hojas_sin_columnas = []

    xls = pd.ExcelFile(filepath)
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
                patente = str(row.get(col_map['patente'], '')).strip().upper().replace('-', '').replace('.', '').replace(' ', '')
                fecha_txt = str(row.get(col_map['fecha'], '')).strip()
                hora_txt = str(row.get(col_map['hora'], '')).strip()
                portico = str(row.get(col_map['puntocobro'], '')).strip()
                monto = _parse_monto(row.get(col_map['monto'], '0'))

                # Fecha real (dayfirst)
                f = pd.to_datetime(fecha_txt, dayfirst=True, errors='coerce')
                if pd.isna(f):
                    errores_fecha += 1
                    continue
                fecha_dt = f.date()

                # Hora HH:MM (acepta HH:MM:SS también)
                hora_tm = None
                for fmt in ('%H:%M:%S', '%H:%M'):
                    try:
                        hora_tm = pd.to_datetime(hora_txt, format=fmt, errors='coerce').time()
                        if hora_tm is not None:
                            break
                    except Exception:
                        continue
                if hora_tm is None and hora_txt:
                    errores_hora += 1  # si vino algo pero no parseó

                if not patente or not fecha_dt or not portico:
                    continue

                data = {
                    "autopista": "SV",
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
                print(f"[SV][Fila {idx}] Error importando: {e} | Datos: {row}")

    print(f"\n[SV] Resumen:")
    print(f"  Hojas procesadas: {hojas_procesadas}")
    print(f"  Filas NUEVAS importadas: {filas_importadas}")
    print(f"  Filas con error de fecha: {errores_fecha}")
    print(f"  Filas con hora inválida (dejadas como None): {errores_hora}")
    if hojas_sin_columnas:
        print(f"  Hojas ignoradas (sin columnas requeridas):")
        for sheet, cols in hojas_sin_columnas:
            print(f"   - {sheet}: columnas={cols}")
    if hojas_procesadas == 0:
        raise ValueError(f"[SV] Ninguna hoja contiene las columnas requeridas: {esperadas}")
    print("[SV] Fin de procesamiento Survias.\n")

    return filas_importadas
