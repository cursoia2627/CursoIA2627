-- Consulta para exportar las preguntas/respuestas candidatas a entrar en el índice.
-- Solo respuestas bien valoradas, respondidas y sin errores.
-- IMPORTANTE: revisar el resultado a mano (quitar datos personales y duplicados)
-- antes de guardarlo como conocimiento/qa_validadas.json.
SELECT id_consulta, Consulta AS pregunta, Respuesta AS respuesta
FROM atencion_cliente
WHERE valoracion = 1
  AND estado_respuesta = 'respondida'
  AND Respuesta IS NOT NULL AND Respuesta <> ''
ORDER BY id_consulta;
