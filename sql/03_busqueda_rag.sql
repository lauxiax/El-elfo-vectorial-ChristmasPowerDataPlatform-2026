/* =====================================================================
   03: recuperacion para el chat del elfo. Sin claves.
   Requiere: 01_config_modelo.sql y 02_catalogo_vectores.sql ya ejecutados
   (modelo ModeloElfo y tabla Regalos con sus vectores),
   y 'external rest endpoint enabled' = 1. El administrador (sysadmin) ya tiene el permiso necesario.

   Recorrido del RAG (visible y escrito): la CARTA se vectoriza y se BUSCA en SQL Server
   (pasos 1 y 2, este procedimiento); la RESPUESTA la redacta el LLM llamado desde la web
   en Python (pasos 3 y 4, en web\elfo_app.py), que recibe solo los regalos recuperados.
   La consulta de busqueda esta escrita aqui; el LLM NO genera SQL ni decide si se busca.

   Sustituye a elfo_rag_v2.sql: la generacion ya no vive en SQL Server.
   ===================================================================== */
USE ElfoVectorial;
GO
-- La generacion sale de SQL Server: se eliminan el procedimiento y la tabla de respuestas de la version anterior.
IF OBJECT_ID('dbo.ElfoRag', 'P') IS NOT NULL DROP PROCEDURE dbo.ElfoRag;
IF OBJECT_ID('dbo.RespuestasEnsayadas', 'U') IS NOT NULL DROP TABLE dbo.RespuestasEnsayadas;
GO

CREATE OR ALTER PROCEDURE dbo.ElfoBuscar
    @deseo NVARCHAR(500),            -- la carta; en el chat llega el texto acumulado de la conversacion
    @maxPrecio DECIMAL(6,2) = NULL   -- filtro opcional de presupuesto (lo extrae la web; parametro tipado, seguro)
AS
BEGIN
    SET NOCOUNT ON;

    /* PASO 1. La carta se convierte en un vector (AI_GENERATE_EMBEDDINGS, SQL Server 2025) */
    DECLARE @qv VECTOR(1536) = AI_GENERATE_EMBEDDINGS(@deseo USE MODEL ModeloElfo);

    /* PASO 2. Recuperacion: los 5 regalos mas cercanos (distancia coseno, menor = mas parecido),
       con el filtro de presupuesto si la conversacion lo pide */
    CREATE TABLE #cerca (Nombre NVARCHAR(80), PrecioEUR DECIMAL(6,2), Descripcion NVARCHAR(400), Distancia FLOAT);
    INSERT #cerca
    SELECT TOP (5) Nombre, PrecioEUR, Descripcion, VECTOR_DISTANCE('cosine', @qv, Vec) AS Distancia
    FROM dbo.Regalos
    WHERE @maxPrecio IS NULL OR PrecioEUR <= @maxPrecio
    ORDER BY Distancia;

    SELECT Nombre, PrecioEUR, Descripcion, Distancia FROM #cerca ORDER BY Distancia;      -- resultado 1

    /* Contexto para el LLM: solo texto de los regalos recuperados (sin distancias ni vectores) */
    DECLARE @contexto NVARCHAR(MAX);
    SELECT @contexto = STRING_AGG(CONCAT(Nombre, N' (', PrecioEUR, N' EUR): ', Descripcion), CHAR(10))
                       WITHIN GROUP (ORDER BY Distancia)
    FROM #cerca;
    SELECT @contexto AS Contexto;                                                           -- resultado 2
END
GO

/* ---- Prueba en SSMS (sin pantalla) ---- */
-- EXEC dbo.ElfoBuscar @deseo = N'mi abuela siempre tiene frío';
-- EXEC dbo.ElfoBuscar @deseo = N'mi abuela siempre tiene frío', @maxPrecio = 20;  -- con presupuesto
-- Respaldo de la demo: grabacion completa de la sesion (la prepara Laura). No hay modo sin conexion.
