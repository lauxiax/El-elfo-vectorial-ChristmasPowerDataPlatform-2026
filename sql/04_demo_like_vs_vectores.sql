/* 05: demo en directo en SSMS: LIKE (palabras) vs vectores (significado).
   Ejecuta cada bloque por separado (selecciona y F5). Solo el bloque 3 llama a OpenAI (1 embedding). */
USE ElfoVectorial;
GO

/* ---------- 1. LIKE: busca el texto literal ---------- */
-- La carta dice: "mi abuela siempre tiene frio"
SELECT Nombre, PrecioEUR FROM dbo.Regalos WHERE Descripcion LIKE N'%mi abuela siempre tiene frío%';  -- 0 filas
SELECT Nombre, PrecioEUR FROM dbo.Regalos WHERE Descripcion LIKE N'%abuela%';                        -- pocas o ninguna
SELECT Nombre, PrecioEUR FROM dbo.Regalos WHERE Descripcion LIKE N'%frío%';                          -- solo si la palabra sale escrita
GO

/* ---------- 2. Lo que guarda la base de datos: un vector de 1536 numeros por regalo ---------- */
SELECT TOP (3) Nombre, Vec FROM dbo.Regalos;
GO

/* ---------- 3. Vectores: busca por significado (la misma frase) ---------- */
DECLARE @deseo NVARCHAR(200) = N'mi abuela siempre tiene frío';
DECLARE @qv VECTOR(1536) = AI_GENERATE_EMBEDDINGS(@deseo USE MODEL ModeloElfo);

SELECT TOP (5) Nombre, PrecioEUR, VECTOR_DISTANCE('cosine', @qv, Vec) AS Distancia   -- menor = mas parecido
FROM dbo.Regalos
ORDER BY Distancia;
GO

/* ---------- 4. Que grite el publico: cambia solo @deseo y compara con LIKE ---------- */
DECLARE @deseo NVARCHAR(200) = N'quiero algo para mirar el cielo';
DECLARE @qv VECTOR(1536) = AI_GENERATE_EMBEDDINGS(@deseo USE MODEL ModeloElfo);

SELECT TOP (5) Nombre, PrecioEUR, VECTOR_DISTANCE('cosine', @qv, Vec) AS Distancia
FROM dbo.Regalos
ORDER BY Distancia;

-- Lo mismo con LIKE (palabra literal de la frase):
SELECT Nombre, PrecioEUR FROM dbo.Regalos WHERE Descripcion LIKE N'%cielo%';
GO

/* ---------- 5. (Opcional) Significado + presupuesto ---------- */
DECLARE @deseo NVARCHAR(200) = N'algo para un amigo que ama la música';
DECLARE @maxPrecio DECIMAL(6,2) = 30.00;
DECLARE @qv VECTOR(1536) = AI_GENERATE_EMBEDDINGS(@deseo USE MODEL ModeloElfo);

SELECT TOP (5) Nombre, PrecioEUR, VECTOR_DISTANCE('cosine', @qv, Vec) AS Distancia
FROM dbo.Regalos
WHERE PrecioEUR <= @maxPrecio
ORDER BY Distancia;
GO
