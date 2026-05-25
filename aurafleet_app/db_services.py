import pyodbc
from .db_utils import get_db_connection

class EnvioService:
    """
    Capa de Servicios de Base de Datos para AuraFleet TMS.
    Encapsula toda la lógica SQL Server en métodos estáticos para el CRUD de EnvioPaquete.
    """

    @staticmethod
    def get_dashboard_stats():
        """
        Ejecuta consultas de agregación (COUNT) en SQL Server y retorna
        las analíticas globales del dashboard de envíos.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            stats = {
                'total_envios': 0,
                'envios_urgentes': 0,
                'envios_transito': 0,
                'envios_entregados': 0
            }
            
            # 1. Total envíos
            cursor.execute("SELECT COUNT(*) FROM EnvioPaquete")
            stats['total_envios'] = cursor.fetchone()[0]
            
            # 2. Envíos urgentes
            cursor.execute("SELECT COUNT(*) FROM EnvioPaquete WHERE esUrgente = 1")
            stats['envios_urgentes'] = cursor.fetchone()[0]
            
            # 3. En tránsito
            cursor.execute("SELECT COUNT(*) FROM EnvioPaquete WHERE estadoEnvio = 'En Transito'")
            stats['envios_transito'] = cursor.fetchone()[0]
            
            # 4. Entregados
            cursor.execute("SELECT COUNT(*) FROM EnvioPaquete WHERE estadoEnvio = 'Entregado'")
            stats['envios_entregados'] = cursor.fetchone()[0]
            
            return stats
        finally:
            conn.close()

    @staticmethod
    def list_envios(search_query='', status_filter='Todos', origin_filter='Todos'):
        """
        Construye una consulta SQL dinámica parametrizada con JOINs a Sucursal y Vehiculo
        para listar y filtrar paquetes de forma segura.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            query = """
            SELECT e.envioId, e.codigoRastreo, e.descripcionContenido, e.pesoKg, e.tamanoPaquete, e.esUrgente, e.estadoEnvio,
                   so.nombreSucursal AS sucursalOrigen, sd.nombreSucursal AS sucursalDestino, 
                   v.placaVehiculo, v.vehiculoId
            FROM EnvioPaquete e
            INNER JOIN Sucursal so ON e.sucursalOrigenId = so.sucursalId
            INNER JOIN Sucursal sd ON e.sucursalDestinoId = sd.sucursalId
            LEFT JOIN Vehiculo v ON e.vehiculoTransportadorId = v.vehiculoId
            """
            
            where_clauses = []
            params = []
            
            # Búsqueda por texto (código de rastreo, contenido o ID si es numérico)
            if search_query:
                if search_query.isdigit():
                    where_clauses.append("(e.envioId = ? OR e.codigoRastreo LIKE ? OR e.descripcionContenido LIKE ?)")
                    params.extend([int(search_query), f"%{search_query}%", f"%{search_query}%"])
                else:
                    where_clauses.append("(e.codigoRastreo LIKE ? OR e.descripcionContenido LIKE ?)")
                    params.extend([f"%{search_query}%", f"%{search_query}%"])
                    
            # Filtro por Estado
            if status_filter and status_filter != 'Todos':
                where_clauses.append("e.estadoEnvio = ?")
                params.append(status_filter)
                
            # Filtro por Sucursal de Origen
            if origin_filter and origin_filter != 'Todos':
                where_clauses.append("e.sucursalOrigenId = ?")
                params.append(int(origin_filter))
                
            if where_clauses:
                query += " WHERE " + " AND ".join(where_clauses)
                
            query += " ORDER BY e.envioId DESC"
            
            cursor.execute(query, params)
            
            columns = [column[0] for column in cursor.description]
            envios = []
            for row in cursor.fetchall():
                envios.append(dict(zip(columns, row)))
            return envios
        finally:
            conn.close()

    @staticmethod
    def get_envio_by_id(envio_id):
        """
        Obtiene un envío por su ID para editar.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            query = """
            SELECT envioId, codigoRastreo, descripcionContenido, pesoKg, tamanoPaquete, 
                   esUrgente, estadoEnvio, sucursalOrigenId, sucursalDestinoId, vehiculoTransportadorId
            FROM EnvioPaquete
            WHERE envioId = ?
            """
            cursor.execute(query, (envio_id,))
            row = cursor.fetchone()
            if not row:
                return None
                
            columns = [column[0] for column in cursor.description]
            return dict(zip(columns, row))
        finally:
            conn.close()

    @staticmethod
    def get_branches():
        """
        Retorna la lista de todas las sucursales para poblar dropdowns.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT sucursalId, nombreSucursal, nombreSucursal AS nombre, ciudadSucursal, ciudadSucursal AS ciudad FROM Sucursal ORDER BY nombreSucursal ASC")
            columns = [column[0] for column in cursor.description]
            branches = []
            for row in cursor.fetchall():
                branches.append(dict(zip(columns, row)))
            return branches
        finally:
            conn.close()

    @staticmethod
    def get_vehicles():
        """
        Retorna la lista de todos los vehículos para poblar dropdowns.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT vehiculoId, placaVehiculo, placaVehiculo AS placa, marcaVehiculo, marcaVehiculo AS marca, modeloVehiculo, modeloVehiculo AS modelo, anioFabricacion FROM Vehiculo ORDER BY placaVehiculo ASC")
            columns = [column[0] for column in cursor.description]
            vehicles = []
            for row in cursor.fetchall():
                vehicles.append(dict(zip(columns, row)))
            return vehicles
        finally:
            conn.close()

    @staticmethod
    def create_envio(codigo, contenido, peso, tamano, es_urgente, origen_id, destino_id, vehiculo_id=None):
        """
        Crea un envío en la base de datos generando la PK manualmente (MAX + 1).
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            # Generación de ID no IDENTITY
            cursor.execute("SELECT ISNULL(MAX(envioId), 0) + 1 FROM EnvioPaquete")
            nuevo_envio_id = cursor.fetchone()[0]
            
            # Conversión de urgencia a BIT (0 o 1)
            urgente_bit = 1 if es_urgente else 0
            
            # Estado por defecto al registrar es 'Registrado'
            query = """
            INSERT INTO EnvioPaquete (envioId, codigoRastreo, descripcionContenido, pesoKg, tamanoPaquete, 
                                     esUrgente, estadoEnvio, sucursalOrigenId, sucursalDestinoId, vehiculoTransportadorId)
            VALUES (?, ?, ?, ?, ?, ?, 'Registrado', ?, ?, ?)
            """
            
            cursor.execute(
                query, 
                (nuevo_envio_id, codigo, contenido, peso, tamano, urgente_bit, origen_id, destino_id, vehiculo_id)
            )
            conn.commit()
            return True
        finally:
            conn.close()

    @staticmethod
    def update_envio(envio_id, estado, vehiculo_id=None):
        """
        Actualiza el estado de envío y el vehículo transportador.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            query = """
            UPDATE EnvioPaquete
            SET estadoEnvio = ?, vehiculoTransportadorId = ?
            WHERE envioId = ?
            """
            cursor.execute(query, (estado, vehiculo_id, envio_id))
            conn.commit()
            return True
        finally:
            conn.close()

    @staticmethod
    def delete_envio(envio_id):
        """
        Cancela y elimina un envío del sistema.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM EnvioPaquete WHERE envioId = ?", (envio_id,))
            conn.commit()
            return True
        finally:
            conn.close()

    @staticmethod
    def export_envios_to_json():
        """
        Consulta todos los envíos y sus relaciones, construyendo una estructura NoSQL jerárquica.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            query = """
            SELECT e.envioId, e.codigoRastreo, e.descripcionContenido, e.pesoKg, e.tamanoPaquete, e.esUrgente, e.estadoEnvio,
                   so.sucursalId AS origenId, so.nombreSucursal AS origenNombre, so.ciudadSucursal AS origenCiudad, so.direccionSucursal AS origenDireccion,
                   sd.sucursalId AS destinoId, sd.nombreSucursal AS destinoNombre, sd.ciudadSucursal AS destinoCiudad, sd.direccionSucursal AS destinoDireccion,
                   v.vehiculoId, v.placaVehiculo, v.marcaVehiculo, v.modeloVehiculo
            FROM EnvioPaquete e
            INNER JOIN Sucursal so ON e.sucursalOrigenId = so.sucursalId
            INNER JOIN Sucursal sd ON e.sucursalDestinoId = sd.sucursalId
            LEFT JOIN Vehiculo v ON e.vehiculoTransportadorId = v.vehiculoId
            ORDER BY e.envioId ASC
            """
            cursor.execute(query)
            
            nosql_documents = []
            for row in cursor.fetchall():
                (e_id, cod, cont, peso, tam, urg, est,
                 so_id, so_nom, so_ciud, so_dir,
                 sd_id, sd_nom, sd_ciud, sd_dir,
                 v_id, v_placa, v_marca, v_mod) = row
                
                # Armar subdocumentos de Sucursales
                sucursal_origen = {
                    "sucursalId": so_id,
                    "nombre": so_nom,
                    "ciudad": so_ciud,
                    "direccion": so_dir
                }
                
                sucursal_destino = {
                    "sucursalId": sd_id,
                    "nombre": sd_nom,
                    "ciudad": sd_ciud,
                    "direccion": sd_dir
                }
                
                # Armar subdocumento de Vehículo
                vehiculo_transportador = None
                if v_id is not None:
                    vehiculo_transportador = {
                        "vehiculoId": v_id,
                        "placa": v_placa,
                        "marca": v_marca,
                        "modelo": v_mod
                    }
                
                # Armar el documento principal desnormalizado
                doc = {
                    "envioId": e_id,
                    "codigoRastreo": cod,
                    "descripcionContenido": cont,
                    "pesoKg": float(peso) if peso is not None else 0.0,
                    "tamanoPaquete": tam,
                    "esUrgente": bool(urg),
                    "estadoEnvio": est,
                    "sucursal_origen": sucursal_origen,
                    "sucursal_destino": sucursal_destino,
                    "vehiculo_transportador": vehiculo_transportador
                }
                nosql_documents.append(doc)
                
            return nosql_documents
        finally:
            conn.close()
