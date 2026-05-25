from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from .db_services import EnvioService

def check_session(view_func):
    """
    Decorador personalizado para proteger las vistas.
    Si el usuario no está logueado en la sesión, lo redirige al login.
    """
    def wrapper(request, *args, **kwargs):
        if 'fleet_user_id' not in request.session:
            messages.error(request, "Por favor, inicia sesión para acceder al sistema de flotas.")
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return wrapper


def login_view(request):
    """
    Controlador de Login: Autentica al personal de logística.
    Usa credenciales del portal administrativo de AuraFleet: admin@aurafleet.com / fleetadmin123.
    """
    if 'fleet_user_id' in request.session:
        return redirect('envios_list')
        
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '').strip()
        
        if not (email and password):
            messages.error(request, "Todos los campos son obligatorios.")
            return render(request, 'aurafleet_app/login.html')
            
        # Credenciales preestablecidas para evaluación escolar / académica
        if email == 'admin@aurafleet.com' and password == 'fleetadmin123':
            request.session['fleet_user_id'] = 888888
            request.session['fleet_user_name'] = "Coordinador de Logística"
            request.session['fleet_user_role'] = "Administrador"
            messages.success(request, "¡Sesión iniciada correctamente en AuraFleet TMS!")
            return redirect('envios_list')
        else:
            messages.error(request, "El correo de acceso o la clave ingresada son inválidos.")
            
    return render(request, 'aurafleet_app/login.html')


def logout_view(request):
    """
    Cierra la sesión y redirige al login del sistema de flotas.
    """
    request.session.flush()
    messages.success(request, "Sesión cerrada correctamente en AuraFleet TMS.")
    return redirect('login')


@check_session
def envios_list(request):
    """
    Controlador READ: Lista los envíos activos, carga estadísticas y
    permite buscar por texto e ID y filtrar por sucursal de origen.
    """
    search_query = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()
    origin_filter = request.GET.get('origin', '').strip()
    
    try:
        # Cargar métricas e información del servicio
        stats = EnvioService.get_dashboard_stats()
        envios = EnvioService.list_envios(search_query, status_filter, origin_filter)
        branches = EnvioService.get_branches()
    except Exception as e:
        stats = {'total_envios': 0, 'envios_urgentes': 0, 'envios_transito': 0, 'envios_entregados': 0}
        envios = []
        branches = []
        messages.error(request, f"Error de conexión SQL Server: {e}")
        
    context = {
        'envios': envios,
        'stats': stats,
        'branches': branches,
        'search_query': search_query,
        'status_filter': status_filter,
        'origin_filter': origin_filter
    }
    return render(request, 'aurafleet_app/lista_envios.html', context)


@check_session
def envio_crear(request):
    """
    Controlador CREATE: Despacha un nuevo paquete de forma segura.
    """
    # Cargar dropdowns de la BD
    try:
        branches = EnvioService.get_branches()
        vehicles = EnvioService.get_vehicles()
    except Exception as e:
        branches = []
        vehicles = []
        messages.error(request, f"Error al cargar recursos de base de datos: {e}")
        
    if request.method == 'POST':
        codigo = request.POST.get('codigoRastreo', '').strip()
        contenido = request.POST.get('descripcionContenido', '').strip()
        peso = request.POST.get('pesoKg', '').strip()
        tamano = request.POST.get('tamanoPaquete', '').strip()
        es_urgente = request.POST.get('esUrgente') == 'on'
        origen_id = request.POST.get('sucursalOrigenId', '').strip()
        destino_id = request.POST.get('sucursalDestinoId', '').strip()
        vehiculo_id = request.POST.get('vehiculoTransportadorId', '').strip()
        
        # Validar campos requeridos
        if not (codigo and contenido and peso and tamano and origen_id and destino_id):
            messages.error(request, "Por favor rellene todos los campos obligatorios.")
            return render(request, 'aurafleet_app/formulario_envio.html', {
                'action': 'crear', 'branches': branches, 'vehicles': vehicles
            })
            
        # Validar sucursales distintas
        if origen_id == destino_id:
            messages.error(request, "La sucursal de origen y destino no pueden ser la misma.")
            return render(request, 'aurafleet_app/formulario_envio.html', {
                'action': 'crear', 'branches': branches, 'vehicles': vehicles,
                'form_data': request.POST
            })
            
        # Parsear vehículo nulo
        vehiculo_val = int(vehiculo_id) if (vehiculo_id and vehiculo_id != 'None') else None
        
        try:
            EnvioService.create_envio(
                codigo, contenido, float(peso), tamano, es_urgente, 
                int(origen_id), int(destino_id), vehiculo_val
            )
            messages.success(request, f"¡Paquete '{codigo}' registrado y despachado con éxito!")
            return redirect('envios_list')
        except Exception as e:
            err_str = str(e)
            if "2627" in err_str or "duplicate" in err_str.lower() or "unique" in err_str.lower():
                messages.error(request, f"El código de rastreo '{codigo}' ya está asignado a otro paquete.")
            elif "547" in err_str or "check" in err_str.lower():
                messages.error(request, "Error de restricción CHECK: Revise que el tamaño del paquete sea correcto.")
            else:
                messages.error(request, f"Error al guardar en base de datos: {e}")
                
    return render(request, 'aurafleet_app/formulario_envio.html', {
        'action': 'crear', 'branches': branches, 'vehicles': vehicles
    })


@check_session
def envio_editar(request, envio_id):
    """
    Controlador UPDATE: Actualiza el estado y asigna vehículos a un envío.
    """
    try:
        envio = EnvioService.get_envio_by_id(envio_id)
        if not envio:
            messages.error(request, "El envío especificado no existe.")
            return redirect('envios_list')
            
        branches = EnvioService.get_branches()
        vehicles = EnvioService.get_vehicles()
    except Exception as e:
        messages.error(request, f"Error al recuperar datos: {e}")
        return redirect('envios_list')
        
    if request.method == 'POST':
        estado = request.POST.get('estadoEnvio', '').strip()
        vehiculo_id = request.POST.get('vehiculoTransportadorId', '').strip()
        
        if not estado:
            messages.error(request, "El estado del envío es obligatorio.")
            return render(request, 'aurafleet_app/formulario_envio.html', {
                'action': 'editar', 'envio': envio, 'branches': branches, 'vehicles': vehicles
            })
            
        vehiculo_val = int(vehiculo_id) if (vehiculo_id and vehiculo_id != 'None') else None
        
        try:
            EnvioService.update_envio(envio_id, estado, vehiculo_val)
            messages.success(request, f"¡Envío '{envio['codigoRastreo']}' actualizado correctamente!")
            return redirect('envios_list')
        except Exception as e:
            err_str = str(e)
            if "547" in err_str or "check" in err_str.lower():
                messages.error(request, "Error de restricción CHECK: El estado seleccionado no es permitido por la base de datos.")
            else:
                messages.error(request, f"Error al actualizar la base de datos: {e}")
                
    return render(request, 'aurafleet_app/formulario_envio.html', {
        'action': 'editar', 'envio': envio, 'branches': branches, 'vehicles': vehicles
    })


@check_session
def envio_eliminar(request, envio_id):
    """
    Controlador DELETE: Da de baja un envío.
    """
    if request.method == 'POST':
        try:
            EnvioService.delete_envio(envio_id)
            messages.success(request, "El paquete ha sido dado de baja del sistema correctamente.")
        except Exception as e:
            messages.error(request, f"Error al eliminar en la base de datos: {e}")
            
    return redirect('envios_list')


@check_session
def envio_exportar_json(request):
    """
    Controlador EXPORT: Genera la descarga del archivo NoSQL JSON jerárquico.
    """
    try:
        nosql_data = EnvioService.export_envios_to_json()
        response = JsonResponse(nosql_data, safe=False, json_dumps_params={'indent': 2})
        response['Content-Disposition'] = 'attachment; filename="aurafleet_envios_document_db.json"'
        return response
    except Exception as e:
        messages.error(request, f"Error al exportar datos relacionales a NoSQL: {e}")
        return redirect('envios_list')
