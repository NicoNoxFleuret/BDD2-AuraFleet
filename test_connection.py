import os
import sys
import django

# Configurar el entorno de Django para poder importar utilidades
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aurafleet_project.settings')
django.setup()

from aurafleet_app.db_utils import get_db_connection

def run_diagnostics():
    print("=" * 70)
    print(" DIAGNÓSTICO DE CONEXIÓN A BASE DE DATOS - AURAFLEET TMS")
    print("=" * 70)
    
    conn = None
    try:
        conn = get_db_connection()
        print("[+] Conexión exitosa a SQL Server!")
        
        # Consultar algunas tablas del negocio para validar el esquema
        cursor = conn.cursor()
        
        # Cantidad de envíos
        cursor.execute("SELECT COUNT(*) FROM EnvioPaquete")
        envios_count = cursor.fetchone()[0]
        print(f"[+] Cantidad de envíos en 'EnvioPaquete': {envios_count}")
        
        # Cantidad de sucursales
        cursor.execute("SELECT COUNT(*) FROM Sucursal")
        sucursales_count = cursor.fetchone()[0]
        print(f"[+] Cantidad de sucursales en 'Sucursal': {sucursales_count}")
        
        # Cantidad de vehículos
        cursor.execute("SELECT COUNT(*) FROM Vehiculo")
        vehiculos_count = cursor.fetchone()[0]
        print(f"[+] Cantidad de vehículos en 'Vehiculo': {vehiculos_count}")
        
        print("=" * 70)
        print(" [OK] DIAGNÓSTICO COMPLETADO SIN ERRORES")
        print("=" * 70)
        
    except Exception as e:
        print(f"[-] ERROR DE CONEXIÓN O CONFIGURACIÓN:")
        print(f"    {e}")
        print("=" * 70)
        sys.exit(1)
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    run_diagnostics()
