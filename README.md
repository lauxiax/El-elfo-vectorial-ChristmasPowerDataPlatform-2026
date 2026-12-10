# El elfo vectorial

Demo de RAG para Christmas Power Data Platform 2026: un elfo busca regalos por significado con SQL Server 2025 y redacta una respuesta con OpenAI.

## Instalación y arranque

La demo requiere Windows, SQL Server 2025 y SSMS, Python 3.10 o superior, [Microsoft ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server) y una clave de la API de OpenAI con acceso y saldo. Necesita internet; la facturación de la API es independiente de ChatGPT.

### 1. Preparar Python

Abre PowerShell en la carpeta del proyecto y crea el entorno:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pyodbc
```

No hace falta activar el entorno: `lanzar_elfo.bat` detecta `.venv` automáticamente.

### 2. Preparar SQL Server

Conecta en SSMS a tu instancia con autenticación de Windows. La configuración predeterminada es `localhost\MSSQLSERVER01`; puede ser distinta en otros equipos.

Ejecuta estos scripts en SSMS **en orden** y detente si alguno da error:

1. `sql\01_config_modelo.sql`: copia el contenido a una consulta nueva, sustituye los marcadores por valores propios y ejecútala con permisos de administrador. No guardes la consulta con claves o contraseñas reales.
2. `sql\02_catalogo_vectores.sql`: crea el catálogo de 1000 regalos y genera sus vectores mediante la API. **Borra y recrea `dbo.Regalos`**; úsalo solo en la instalación inicial. Generar los 1000 embeddings llama a OpenAI y tiene coste según la tarifa vigente.
3. `sql\03_busqueda_rag.sql`: crea el procedimiento `dbo.ElfoBuscar`.

Comprueba en SSMS que los 1000 regalos tienen vector:

```sql
USE ElfoVectorial;
SELECT COUNT(*) AS Total, COUNT(Vec) AS ConVector FROM dbo.Regalos;
```

Ambos resultados deben ser 1000. Para probar la búsqueda:

```sql
EXEC dbo.ElfoBuscar @deseo = N'mi abuela siempre tiene frío';
```

`sql\04_demo_like_vs_vectores.sql` contiene las consultas de la demo en SSMS (LIKE frente a vectores); ejecuta cada bloque por separado, ya que algunos llaman a la API.

### 3. Ejecutar la aplicación

La cadena de conexión predeterminada está en `[database]` dentro de `web\config\app.ini`; puedes cambiar ahí la instancia. También puedes definir `ELFO_CONN` en la misma PowerShell antes de lanzar, sustituyendo `MI_SERVIDOR`; esta variable prevalece sobre el archivo:

```powershell
$env:ELFO_CONN = 'Driver={ODBC Driver 18 for SQL Server};' +
    'Server=MI_SERVIDOR;Database=ElfoVectorial;' +
    'Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;'
```

En un entorno local `TrustServerCertificate=yes` evita errores con un certificado no confiable; para producción, usa un certificado válido. No guardes contraseñas en el archivo de configuración; si la conexión requiere credenciales, usa una variable de entorno.

Ejecuta `.\lanzar_elfo.bat` desde PowerShell o abre el archivo con doble clic. El lanzador reutiliza `ELFO_OPENAI_KEY` si ya está definida; si no, pide la clave. Cuando la solicite, pega solo la clave. Después abre [http://127.0.0.1:8000](http://127.0.0.1:8000) y prueba «mi abuela siempre tiene frío». Deja abierta la ventana del servidor; `Ctrl+C` lo detiene.

En pantallas anchas, el chat aparece a la derecha y la conversación se desplaza dentro de su panel. En pantallas estrechas utiliza la disposición vertical. El enlace anterior `/v2` sigue abriendo la misma página.

La credencial de SQL Server genera embeddings y `ELFO_OPENAI_KEY` permite a Python redactar respuestas. Para cambiar la clave sin reconstruir el catálogo, actualiza ambas por separado:

1. En SSMS, ejecuta la consulta con la clave nueva, sin guardar ni compartirla:

   ```sql
   USE ElfoVectorial;
   ALTER DATABASE SCOPED CREDENTIAL [https://api.openai.com]
   WITH IDENTITY = 'HTTPEndpointHeaders',
   SECRET = '{"Authorization":"Bearer PEGA_AQUI_LA_CLAVE_NUEVA"}';
   ```

2. Detén la aplicación con `Ctrl+C`. En PowerShell, borra la variable anterior y vuelve a arrancar para que el BAT solicite la clave nueva:

   ```powershell
   Remove-Item Env:\ELFO_OPENAI_KEY -ErrorAction SilentlyContinue
   .\lanzar_elfo.bat
   ```

3. Prueba el chat completo. Si arrancas con doble clic y una variable antigua está definida en Windows, utiliza PowerShell para asegurarte de que se solicita la clave nueva.

No guardes ni compartas claves reales. Cambiar solo una de las dos credenciales no actualiza la otra.

### Comprobaciones y problemas

Con la aplicación detenida, prueba la conexión SQL sin llamar a OpenAI:

```powershell
.\.venv\Scripts\python.exe tests\test_conexion.py
```

Las pruebas unitarias no necesitan conexión a SQL Server ni llaman a OpenAI:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

El verificador completo comprueba SQL y requiere `ELFO_OPENAI_KEY`; realiza una llamada de pago a OpenAI:

```powershell
$clave = Read-Host 'Pega SOLO tu clave de OpenAI' -AsSecureString
$env:ELFO_OPENAI_KEY = [System.Net.NetworkCredential]::new('', $clave).Password
.\.venv\Scripts\python.exe tests\verificar_setup.py
```

Los scripts y las pruebas Python están en `tests\`. La prueba de conexión SQL no utiliza la API; el verificador completo sí genera una respuesta para comprobarla.

| Problema | Qué revisar |
|---|---|
| `No module named pyodbc` | Instala el paquete en `.venv` como en el paso 1. |
| `IM002` o driver no encontrado | Instala ODBC Driver 18. |
| Certificado no confiable | Revisa la conexión y el certificado; en local puede usarse `TrustServerCertificate=yes`. |
| Base inexistente o login fallido | Comprueba instancia, base, autenticación y `ELFO_CONN`. |
| Vectores `NULL` o error 429 | Revisa saldo y límites de la API y comprueba `COUNT(Vec)`. |
| Falta `ELFO_OPENAI_KEY` o error 401 | Borra la variable antigua, reinicia con el BAT e introduce una clave vigente. |
| Puerto 8000 ocupado | Detén la aplicación anterior antes de arrancar otra. |

## Documentación

Los scripts están en `sql\`: ejecuta `01_config_modelo.sql`, `02_catalogo_vectores.sql` y `03_busqueda_rag.sql` en ese orden. `04_demo_like_vs_vectores.sql` contiene las consultas de la demo (LIKE frente a vectores).

La aplicación, el prompt del LLM, el modelo, la consulta de búsqueda, la memoria de conversación y la cadena de conexión están en `web\` y `web\config\app.ini`; la animación ilustrativa está en `web\animaciones\`. El lanzador permanece en la raíz. Los PDF actualizados están en `docs\` y la presentación en `ppt\`.

## Antes de publicar

No subas claves, contraseñas ni archivos privados. La plantilla compartible es `sql\01_config_modelo.sql`; guarda tus claves en archivos locales excluidos por `.gitignore`. Revisa igualmente los archivos que vayas a publicar: `.gitignore` no elimina archivos ya rastreados ni secretos del historial.
