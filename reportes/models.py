# C:\Proyectos\TagOS\reportes\models.py
from django.db import models

class Transito(models.Model):
    AUTOPISTAS = [
        ('AC',  'Autopista Central'),
        ('CN',  'Costanera Norte'),
        ('VS',  'Vespucio Sur'),
        ('AVN', 'Vespucio Norte'),
        ('VO',  'Vespucio Oriente'),
        ('RM',  'Ruta del Maipo'),
        ('SA',  'Santiago - San Antonio'),
        ('VB',  'Valle del Bio Bio'),
        ('CA',  'Costa Arauco'),
        ('SV',  'Survias Maule'),
        ('RC',  'Ruta Sur Chillán-Collipolli'),
    ]

    autopista = models.CharField(max_length=3, choices=AUTOPISTAS, verbose_name="Autopista")
    patente = models.CharField(max_length=10, verbose_name="Patente")
    fecha = models.DateField(verbose_name="Fecha del paso")
    hora = models.TimeField(verbose_name="Hora del paso", null=True, blank=True)
    portico = models.CharField(max_length=80, verbose_name="Pórtico/Tramo")
    monto = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Monto ($)")
    archivo_origen = models.CharField(max_length=120, verbose_name="Archivo origen")
    creado = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de registro")

    # Clave canónica para unicidad (hash)
    fingerprint = models.CharField(max_length=64, unique=True, db_index=True)

    class Meta:
        verbose_name = "Tránsito"
        verbose_name_plural = "Tránsitos"
        ordering = ['-fecha', '-hora']

    def __str__(self):
        return f"{self.patente} - {self.get_autopista_display()} - {self.fecha} {self.hora or ''}"
