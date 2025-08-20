from django.contrib import admin
from .models import Transito

@admin.register(Transito)
class TransitoAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'hora', 'patente', 'autopista', 'portico', 'monto')
    list_filter = ('autopista', 'patente')
    search_fields = ('patente', 'portico', 'archivo_origen')
    date_hierarchy = 'fecha'
