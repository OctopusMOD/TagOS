from reportes.models import Transito
from reportes.utils.fingerprint import build_fingerprint

def save_transito_unico(data: dict) -> bool:
    """
    Inserta un Transito si no existe (según fingerprint).
    data debe incluir: autopista, patente, fecha, hora (opcional), portico, monto, archivo_origen
    Campos opcionales reconocidos: 'sentido', 'extra_id'
    Retorna True si insertó, False si ya existía.
    """
    fp = build_fingerprint(
        autopista=data.get("autopista"),
        patente=data.get("patente"),
        fecha=data.get("fecha"),
        hora=data.get("hora"),
        portico=data.get("portico"),
        monto=data.get("monto"),
        sentido=data.get("sentido", ""),
        extra_id=data.get("extra_id", ""),
    )
    data = {**data, "fingerprint": fp}
    # Usamos update_or_create para mantener otros campos actualizados si cambian mínimos
    obj, created = Transito.objects.update_or_create(
        fingerprint=fp,
        defaults=data,
    )
    return created
