"""Verifica SQL Server y realiza una llamada de prueba a OpenAI."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from test_conexion import comprobar_conexion
from web import elfo_app


def main():
    if not os.environ.get("ELFO_OPENAI_KEY"):
        raise RuntimeError("Falta la variable de entorno ELFO_OPENAI_KEY.")

    servidor, base_datos = comprobar_conexion()
    print(f"Conexion SQL correcta: servidor={servidor}, base de datos={base_datos}")

    mensajes = [
        {"role": "system", "content": "Responde únicamente: conexión OpenAI correcta."},
        {"role": "user", "content": "Prueba de conexión."},
    ]
    respuesta = "".join(elfo_app.contar_en_directo(mensajes)).strip()
    if not respuesta:
        raise RuntimeError("OpenAI no devolvió texto en la respuesta de prueba.")
    print(f"Conexion OpenAI correcta: {respuesta}")


if __name__ == "__main__":
    main()
