from django import forms

AUTOPISTA_CHOICES = [
    ('AC', 'Autopista Central'),
    ('AVN', 'Vespucio Norte'),
    ('RM', 'Ruta del Maipo'),
    ('VO', 'Vespucio Oriente'),
    ('CN' , 'Costanera Norte'),
    ('SA', 'Santiago - San Antonio'),
    ('VS', 'Vespucio Sur'),
    ('VB', 'Valle del Bio Bio'),
    ('CA', 'Costa Arauco'),
    ('SV', 'Survias Maule'),
    ('RC', 'Ruta Sur Chillán-Collipulli'),
    # Puedes agregar más autopistas aquí en el futuro
]

class ArchivoTransitoForm(forms.Form):
    autopista = forms.ChoiceField(choices=AUTOPISTA_CHOICES, label="Autopista")
    archivo = forms.FileField(label="Archivo (Excel o CSV)")
