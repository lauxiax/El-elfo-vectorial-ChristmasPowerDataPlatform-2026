/* =====================================================================
   01: configuracion inicial. Copia el contenido a una consulta sin guardar en SSMS,
   sustituye los marcadores y ejecuta con una conexion de administrador.
   Preparacion inicial: recrea el modelo y la credencial si ya existen.
   Para cambiar solo la API key, consulta README.md.
   ===================================================================== */

/* ---- 0.1 Base de datos y endpoint REST (a nivel de servidor) ---- */
USE master;
GO
IF DB_ID('ElfoVectorial') IS NULL CREATE DATABASE ElfoVectorial;
GO
EXECUTE sp_configure 'external rest endpoint enabled', 1;
RECONFIGURE WITH OVERRIDE;
GO

/* ---- 0.2 Clave maestra de la base (necesaria para credenciales de ambito de base de datos) ---- */
USE ElfoVectorial;
GO
-- Cambia la contrasena por una tuya; no la reutilices en otros sitios.
IF NOT EXISTS (SELECT 1 FROM sys.symmetric_keys WHERE name = '##MS_DatabaseMasterKey##')
    CREATE MASTER KEY ENCRYPTION BY PASSWORD = N'PON_UNA_CONTRASENA_SEGURA';
GO

/* ---- 0.3 Credencial y modelo. Orden de borrado: primero el modelo, luego la credencial ---- */
IF EXISTS (SELECT 1 FROM sys.external_models WHERE name = 'ModeloElfo')
    DROP EXTERNAL MODEL ModeloElfo;
IF EXISTS (SELECT 1 FROM sys.database_scoped_credentials WHERE name = 'https://api.openai.com')
    DROP DATABASE SCOPED CREDENTIAL [https://api.openai.com];
GO
-- Pega tu clave SOLO en la linea del SECRET, en privado. El nombre de la credencial es protocolo + dominio
-- de la URL llamada (regla de CREATE EXTERNAL MODEL); OpenAI espera "Authorization: Bearer <clave>".
CREATE DATABASE SCOPED CREDENTIAL [https://api.openai.com]
WITH IDENTITY = 'HTTPEndpointHeaders',
     SECRET = '{"Authorization": "Bearer PEGA_AQUI_TU_OPENAI_API_KEY"}';
GO
CREATE EXTERNAL MODEL ModeloElfo
WITH (
    LOCATION   = 'https://api.openai.com/v1/embeddings',
    API_FORMAT = 'OpenAI',
    MODEL_TYPE = EMBEDDINGS,
    MODEL      = 'text-embedding-3-small',   -- 1536 dimensiones por defecto
    CREDENTIAL = [https://api.openai.com]
);
GO

/* ---- 0.4 Comprobaciones (si falla alguna, parar y revisar el mensaje SIN copiar la clave) ---- */
SELECT name FROM sys.external_models;                          -- debe aparecer ModeloElfo
SELECT name FROM sys.database_scoped_credentials;              -- debe aparecer https://api.openai.com
DECLARE @v VECTOR(1536) = AI_GENERATE_EMBEDDINGS(N'prueba' USE MODEL ModeloElfo);
IF @v IS NULL
    THROW 50000, 'No se pudo generar el vector. Revisa la clave, el saldo y los limites de OpenAI.', 1;
SELECT N'OK' AS PruebaEmbedding;                               -- llama a la API y tiene coste
GO
