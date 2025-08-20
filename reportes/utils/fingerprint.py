import hashlib
from decimal import Decimal

def _norm_str(x) -> str:
    return (str(x or "").strip().upper())

def _norm_patente(p) -> str:
    return _norm_str(p).replace("-", "").replace(" ", "").replace(".", "")

def _norm_sentido(s) -> str:
    m = {"NORTE":"N","SUR":"S","ESTE":"E","OESTE":"O","N":"N","S":"S","E":"E","O":"O"}
    return m.get(_norm_str(s), "")  # algunos parsers no tienen sentido; quedará vacío

def _norm_monto(m) -> str:
    # Decimal seguro, centavos como entero para evitar float issues
    try:
        val = Decimal(str(m))
    except Exception:
        val = Decimal(0)
    centavos = int(val * 100)
    return str(centavos)

def build_fingerprint(*, autopista, patente, fecha, hora, portico, monto,
                      sentido: str = "", extra_id: str = "", archivo_origen: str = "") -> str:
    """
    Construye un hash determinístico a partir de campos normalizados.
    - sentido y extra_id son opcionales (algunas fuentes entregan ID/folio o sentido)
    - archivo_origen NO lo uso por defecto en el hash (el tránsito es el mismo aunque venga de otro archivo)
    """
    parts = [
        _norm_str(autopista),
        _norm_patente(patente),
        _norm_str(fecha),            # YYYY-MM-DD
        _norm_str(hora or ""),       # HH:MM:SS o vacío
        _norm_str(portico),
        _norm_monto(monto),
        _norm_sentido(sentido),
        _norm_str(extra_id),
    ]
    base = "|".join(parts)
    return hashlib.sha256(base.encode("utf-8")).hexdigest()
