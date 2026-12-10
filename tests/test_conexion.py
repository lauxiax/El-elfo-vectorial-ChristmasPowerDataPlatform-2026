"""Comprobación manual de la conexión SQL Server usada por la aplicación."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from web import elfo_app


def comprobar_conexion():
    conexion = elfo_app.conectar()
    try:
        cursor = conexion.cursor()
        try:
            cursor.execute("SELECT @@SERVERNAME, DB_NAME()")
            fila = cursor.fetchone()
            if fila is None:
                raise RuntimeError("SQL Server no devolvio los datos de conexion.")
            return fila[0], fila[1]
        finally:
            cursor.close()
    finally:
        conexion.close()


def main():
    servidor, base_datos = comprobar_conexion()
    print(f"Conexion SQL correcta: servidor={servidor}, base de datos={base_datos}")


if __name__ == "__main__":
    main()
