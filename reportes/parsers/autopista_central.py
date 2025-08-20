import re
from decimal import Decimal, InvalidOperation

import chardet
import pandas as pd

from reportes.services.save_transito import save_transito_unico


# --- Helpers ---

def leer_csv_robusto(filepath: str) -> pd.DataFrame:
    """
    Detecta codificación y lee CSV con separador ';' (típico export de Excel en CL).
    """
    with open(filepath, 'rb') as f:
        rawdata = f.read(100_000)
        encoding_detected = chardet.detect(rawdata).get('encoding') or 'utf-8'
    return pd.read_csv(filepath, dtype=str, encoding=encoding_detected, sep=';')


def limpiar_patente(p: str) -> str:
    """
    Normaliza patente a formato alfanumérico sin separadores: ABCD12
    """
    return re.sub(r'[^A-Za-z0-9]', '', str(p or '')).upper()


def parse_monto(monto_str) -> Decimal:
    """
    Convierte string chileno a Decimal(2):
      '3.495,31' -> 3495.31
      '$ 451,21' -> 451.21
    """
    s = str(monto_str or '').strip()
    s = s.replace('$', '').replace(' ', '').replace('.', '').replace(',', '.')
    try:
        # Usar Decimal para evitar errores binarios de float
        val = Decimal(s)
        return val.quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return Decimal('0.00')


# --- Import principal ---

def importar_archivo_central(filepath: str, archivo_origen: str) -> int:
    """
    Procesa archivo (CSV ; o Excel) de Autopista Central y guarda tránsitos en BD,
    evitando duplicados mediante fingerprint.
    Retorna la cantidad de nuevos registros insertados.
    """
    # Carga
    if filepath.lower().endswith('.csv'):
        df = leer_csv_robusto(filepath)
    else:
        df = pd.read_excel(filepath, dtype=str)

    # Columnas esperadas por el parser
    # Nombre | RUT | N factura o Boleta | Patente | Pórtico | Eje | Lugar | Fecha | Hora | Tipo de Tarifa | Monto
    columnas_requeridas = {'Patente', 'Pórtico', 'Fecha', 'Hora', 'Monto'}
    faltantes = columnas_requeridas - set(df.columns)
    if faltantes:
        raise ValueError(
            f"Faltan columnas obligatorias: {', '.join(sorted(faltantes))}. "
            f"Columnas detectadas: {list(df.columns)}"
        )

    nuevos = 0

    for _, row in df.iterrows():
        try:
            patente = limpiar_patente(row.get('Patente', ''))
            portico = str(row.get('Pórtico', '') or '').strip()

            # Fecha (dd/mm/yyyy)
            fecha_val = pd.to_datetime(row.get('Fecha', ''), dayfirst=True, errors='coerce')
            fecha = None if pd.isna(fecha_val) else fecha_val.date()

            # Hora (HH:MM:SS) -> puede venir vacía; el modelo acepta null
            hora_val = pd.to_datetime(row.get('Hora', ''), format='%H:%M:%S', errors='coerce')
            hora = None if pd.isna(hora_val) else hora_val.time()

            monto = parse_monto(row.get('Monto', '0'))

            # Reglas mínimas para considerar la fila
            if not patente or not fecha or not portico:
                # fila incompleta -> la saltamos
                continue

            data = {
                "autopista": "AC",
                "patente": patente,
                "fecha": fecha,
                "hora": hora,                 # puede ser None
                "portico": portico,
                "monto": monto,
                "archivo_origen": archivo_origen,
                # opcionales que fortalecen fingerprint si existieran:
                # "sentido": row.get("Sentido", ""),
                # "extra_id": row.get("N factura o Boleta", ""),
            }

            if save_transito_unico(data):
                nuevos += 1

        except Exception as e:
            # Log simple a consola; puedes cambiar a logging si lo prefieres
            print(f"[AC] Error importando fila: {row} -> {e}")

    return nuevos
