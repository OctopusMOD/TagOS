from django.shortcuts import render, redirect
from .forms import ArchivoTransitoForm
from .parsers.autopista_central import importar_archivo_central
from .parsers.vespucio_norte import importar_archivo_vespucio_norte
from .parsers.ruta_del_maipo import importar_archivo_maipo
from .parsers.vespucio_oriente import importar_archivo_vespucio_oriente
from .parsers.costanera_norte import importar_archivo_costanera_norte
from .parsers.santiago_san_antonio import importar_archivo_santiago_san_antonio
from .parsers.vespucio_sur import importar_archivo_vespucio_sur
from .parsers.valle_biobio import importar_archivo_valle_biobio
from .parsers.costa_arauco import importar_archivo_costa_arauco
from .parsers.survias import importar_archivo_survias
from .parsers.ruta_sur import importar_archivo_ruta_sur
import os
from django.conf import settings
from .models import Transito
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
import pandas as pd

def inicio(request):
    return redirect('reporte_transitos')

def cargar_archivo(request):
    if request.method == 'POST':
        form = ArchivoTransitoForm(request.POST, request.FILES)
        mensaje = ""
        if form.is_valid():
            autopista = form.cleaned_data['autopista']
            archivo = form.cleaned_data['archivo']

            upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
            os.makedirs(upload_dir, exist_ok=True)
            filepath = os.path.join(upload_dir, archivo.name)

            with open(filepath, 'wb+') as destination:
                for chunk in archivo.chunks():
                    destination.write(chunk)

            try:
                if autopista == 'AC':
                    importar_archivo_central(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'AVN':
                    importar_archivo_vespucio_norte(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'RM':
                    importar_archivo_maipo(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'VO':
                    importar_archivo_vespucio_oriente(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'CN':
                    importar_archivo_costanera_norte(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'SA':
                    importar_archivo_santiago_san_antonio(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'VS':
                    importar_archivo_vespucio_sur(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'VB':
                    importar_archivo_valle_biobio(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'CA':
                    importar_archivo_costa_arauco(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'SV':
                    importar_archivo_survias(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                elif autopista == 'RC':
                    importar_archivo_ruta_sur(filepath, archivo.name)
                    mensaje = "Archivo procesado correctamente."
                else:
                    mensaje = "No se reconoce la autopista seleccionada."
            except Exception as e:
                mensaje = f"Error procesando archivo: {str(e)}"
        else:
            mensaje = "Formulario inválido. " + str(form.errors)
        # Responde SOLO el mensaje para AJAX (el modal)
        return HttpResponse(mensaje)
    # GET: muestra el form para recarga manual
    return render(request, 'reportes/carga_archivo.html', {'form': ArchivoTransitoForm()})

def reporte_transitos(request):
    transitos = Transito.objects.none()
    patente = request.GET.get('patente')
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    autopista = request.GET.get('autopista')
    page = request.GET.get('page', 1)

    otros_filtros = bool(patente or fecha_inicio or fecha_fin)
    total_monto = 0

    if otros_filtros or (autopista and autopista != ''):
        transitos = Transito.objects.all().order_by('-fecha', '-hora')
        if patente:
            transitos = transitos.filter(patente__icontains=patente)
        if fecha_inicio:
            transitos = transitos.filter(fecha__gte=fecha_inicio)
        if fecha_fin:
            transitos = transitos.filter(fecha__lte=fecha_fin)
        if autopista and autopista != '':
            transitos = transitos.filter(autopista=autopista)
        total_monto = transitos.aggregate(total=Sum('monto'))['total'] or 0

        paginator = Paginator(transitos, 20)
        try:
            transitos_page = paginator.page(page)
        except PageNotAnInteger:
            transitos_page = paginator.page(1)
        except EmptyPage:
            transitos_page = paginator.page(paginator.num_pages)
    else:
        transitos_page = []
        paginator = None
        total_monto = 0

    context = {
        'form': ArchivoTransitoForm(),
        'transitos': transitos_page,
        'patente': patente or '',
        'fecha_inicio': fecha_inicio or '',
        'fecha_fin': fecha_fin or '',
        'autopista': autopista or '',
        'filtros_aplicados': otros_filtros or (autopista and autopista != ''),
        'total_monto': total_monto,
        'page_obj': transitos_page,
        'paginator': paginator,
        'autopistas_choices': [
            ('', 'Todas'),
            ('AC', 'Autopista Central'),
            ('AVN', 'Vespucio Norte'),
            ('RM', 'Ruta del Maipo'),
            ('VO', 'Vespucio Oriente'),
            ('CN', 'Costanera Norte'),
            ('SA', 'Santiago - San Antonio'),
            ('VS', 'Vespucio Sur'),
            ('VB', 'Valle del Bio Bio'),
            ('CA', 'Costa Arauco'),
            ('SV', 'Survias Maule'),
            ('RC', 'Ruta Sur Chillán-Collipolli'),
        ],
    }
    return render(request, 'reportes/reporte_trafico_unificado.html', context)

def tabla_transitos_partial(request):
    transitos = Transito.objects.none()
    patente = request.GET.get('patente')
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    autopista = request.GET.get('autopista')
    page = request.GET.get('page', 1)

    otros_filtros = bool(patente or fecha_inicio or fecha_fin)
    total_monto = 0

    if otros_filtros or (autopista and autopista != ''):
        transitos = Transito.objects.all().order_by('-fecha', '-hora')
        if patente:
            transitos = transitos.filter(patente__icontains=patente)
        if fecha_inicio:
            transitos = transitos.filter(fecha__gte=fecha_inicio)
        if fecha_fin:
            transitos = transitos.filter(fecha__lte=fecha_fin)
        if autopista and autopista != '':
            transitos = transitos.filter(autopista=autopista)
        total_monto = transitos.aggregate(total=Sum('monto'))['total'] or 0

        paginator = Paginator(transitos, 20)
        try:
            transitos_page = paginator.page(page)
        except PageNotAnInteger:
            transitos_page = paginator.page(1)
        except EmptyPage:
            transitos_page = paginator.page(paginator.num_pages)
    else:
        transitos_page = []
        paginator = None
        total_monto = 0

    context = {
        'transitos': transitos_page,
        'page_obj': transitos_page,
        'paginator': paginator,
        'filtros_aplicados': otros_filtros or (autopista and autopista != ''),
        'total_monto': total_monto,
    }
    html = render_to_string('reportes/tabla_transitos_partial.html', context, request=request)
    return JsonResponse({'html': html})

def exportar_transitos_excel(request):
    import openpyxl

    patente = request.GET.get('patente')
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    autopista = request.GET.get('autopista')

    transitos = Transito.objects.all()
    if patente:
        transitos = transitos.filter(patente__icontains=patente)
    if fecha_inicio:
        transitos = transitos.filter(fecha__gte=fecha_inicio)
    if fecha_fin:
        transitos = transitos.filter(fecha__lte=fecha_fin)
    if autopista:
        transitos = transitos.filter(autopista=autopista)
    transitos = transitos.order_by('-fecha', '-hora')

    df = pd.DataFrame(list(transitos.values(
        'fecha', 'hora', 'patente', 'autopista', 'portico', 'monto', 'archivo_origen'
    )))

    if df.empty:
        df = pd.DataFrame(columns=['fecha', 'hora', 'patente', 'autopista', 'portico', 'monto', 'archivo_origen'])

    # Traducir autopista a nombre bonito
    autopistas_dict = dict(Transito.AUTOPISTAS)
    df['autopista'] = df['autopista'].map(autopistas_dict).fillna('')

    # Formatear monto a texto chileno
    def formatear_monto_chileno(m):
        try:
            return '{:,.2f}'.format(float(m)).replace(',', 'X').replace('.', ',').replace('X', '.')
        except Exception:
            return m
    df['Monto'] = df['monto'].apply(formatear_monto_chileno)

    # Renombrar columnas al encabezado bonito
    df.rename(columns={
        'fecha': 'Fecha',
        'hora': 'Hora',
        'patente': 'Patente',
        'autopista': 'Autopista',
        'portico': 'Pórtico',
        'archivo_origen': 'Archivo origen'
        # 'monto': 'Monto', # no, porque la formateada ya es "Monto"
    }, inplace=True)

    # Eliminar columna monto original (si no quieres que salga dos veces)
    if 'monto' in df.columns:
        df.drop(columns=['monto'], inplace=True)

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename=transitos_filtrados.xlsx'

    with pd.ExcelWriter(response, engine='openpyxl', date_format='DD/MM/YYYY', datetime_format='DD/MM/YYYY') as writer:
        df.to_excel(writer, index=False, sheet_name='Tránsitos')
        ws = writer.sheets['Tránsitos']
        # Formato de columnas: Fecha (A), Hora (B)
        for i, row in enumerate(ws.iter_rows(min_row=2, max_row=ws.max_row), start=2):
            if ws['A'+str(i)].value:
                ws['A'+str(i)].number_format = 'DD/MM/YYYY'
            if ws['B'+str(i)].value:
                ws['B'+str(i)].number_format = 'HH:MM:SS'
            # Monto ya está formateado como texto chileno, ¡no se necesita formato!

    return response
