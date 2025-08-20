from django.urls import path
from .views import cargar_archivo, reporte_transitos, tabla_transitos_partial
from . import views

urlpatterns = [
    path('cargar/', cargar_archivo, name='cargar_archivo'),
    path('reporte/', reporte_transitos, name='reporte_transitos'),
    path('reporte/exportar/', views.exportar_transitos_excel, name='exportar_transitos_excel'),
    path('reporte/tabla/', tabla_transitos_partial, name='tabla_transitos_partial'),  # <-- AJAX
]
