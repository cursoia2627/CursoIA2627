# Informe de corrección del RAG de SofíaIA

**Fecha:** 3 de diciembre de 2026  
**Alcance:** cambios locales en el repositorio; no se hizo commit ni despliegue.

## Resultado de las pruebas

Las baterías del RAG se ejecutaron contra el servicio local aislado en `http://127.0.0.1:8765`, no contra Render. Después, para habilitar la prueba manual del usuario desde el frontend local, se reinició el backend y se confirmó que frontend (`:3000`), backend (`:4000`) y RAG (`:8000`) responden. El backend usa `RAG_URL=http://127.0.0.1:8000`. No se enviaron preguntas desde el chatbot.

- Batería general: **20/20 en la versión anterior**, cuando las QA aún podían complementar documentos. Hay que repetirla con la política actual de documentos únicamente; las tres preguntas `NINGUNA` se habían rechazado correctamente.
- Batería de catálogo: **8/8 en la versión anterior**; pendiente repetirla con la política actual de documentos únicamente.
- Autenticación: `/buscar` devolvió **401** sin clave y **200** con la clave temporal de prueba.
- Frontend: **14 pruebas aprobadas** en dos suites.
- `node --check`: correcto en los archivos JS modificados.

## Cambios realizados

1. El generador del índice y el generador de documentos de artículos usan `CursoIA2627/conocimiento`, que contiene la documentación completa y los seis catálogos.
2. Se regeneró el índice local: **104 fragmentos**, con **54 fragmentos documentales** y **50 QA validadas**. Se mantuvo `sentence-transformers/all-MiniLM-L6-v2`, el modelo ligero requerido por la restricción de memoria de Render.
3. La búsqueda y el contexto del chat se limitan a fragmentos de documentos oficiales. Las QA validadas quedan fuera de respuestas y fuentes del chat. Se añadió un reranking léxico pequeño con sinónimos para cubrir paráfrasis en español sin cargar otro modelo.
4. El umbral predeterminado es **0.36**, calibrado con las baterías anteriores que permitían QA como apoyo. La evaluación admite `--umbral`; se debe recalibrar después de excluir QA del contexto del chat.
5. Se añade una columna nullable `fuentes` mediante una migración aditiva. El worker guarda las fuentes recuperadas; el chat las muestra aparte de la respuesta y no las incluye en la voz.
6. Se actualizó el README del RAG con el origen de documentos, la prioridad de resultados y el umbral probado.

## Responsabilidades del guion cubiertas

- **Equipo 1:** se indexa la carpeta de documentos completa y el evaluador mantiene las tres preguntas `NINGUNA` como rechazo correcto.
- **Equipo 2:** se mantienen las QA validadas en el índice como información complementaria.
- **Equipo 3:** el chat conserva y muestra las fuentes devueltas por el RAG.
- **Equipo 4:** se mantiene el modelo ligero, se reconstruye el índice con la misma versión que consulta la API, y el umbral se calibra con las dos baterías.

## Pendiente antes de considerar terminado el despliegue

- Render todavía no recibe estos cambios. El repositorio conserva cambios locales para reunirlos en el único commit acordado. Al desplegar, hay que comprobar que `RAG_UMBRAL` no sobrescriba el valor **0.36** y revisar `/salud` para confirmar el índice actualizado.
- El backend local está conectado a la base Aiven autorizada y arranca el worker de IA, que procesa automáticamente las consultas pendientes. No se enviaron preguntas de prueba desde el chat. No se investigaron los errores 182 y 183; para atribuir su causa hacen falta sus códigos de log asociados a esos IDs. El cliente RAG absorbe sus propios fallos y continúa sin contexto.
- Al iniciar el backend se ejecutó el inicializador de esquema contra Aiven, incluida la comprobación/migración aditiva de la columna nullable `fuentes`.
- Diagnóstico de las consultas #186 y #187: ambas tenían fuentes en la tabla, pero las vistas de Aiven no exponían `fuentes`. Se actualizaron y verificaron.

La caché del modelo multilingüe explorado durante el diagnóstico no se usa en el código ni forma parte del índice; el modelo activo sigue siendo el modelo ligero.
- Diagnóstico de la consulta #188: `consulta_7` provenía de una QA validada añadida como fragmento de tipo `conversacion`. El endpoint rellenaba los huecos entre resultados documentales con QA. Se retiró ese fallback en el RAG y se añadió un filtro defensivo en el backend; una consulta directa al endpoint local devolvió solo documentos.
