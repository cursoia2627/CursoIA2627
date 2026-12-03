# RAG para SofíaIA (IA para Todos)

Estructura
- `../conocimiento/`  Documentación oficial redactada por el Equipo 1 y destino de los catálogos generados desde la tabla de artículos. Es la fuente predeterminada del índice RAG.
- `datos/`         catálogo en CSV, generador de documentos, QA validadas y preguntas de prueba → Equipos 1 y 2
- `servicio_rag/`  API FastAPI + generador del índice → Equipo 4
- `evaluacion/`    script que puntúa el sistema con 20 preguntas (+ 8 del catálogo)
Los cambios para la web (backend Node, React, SQL de artículos y pedidos) están en `../parche-web/`.

Orden rápido (detalle en la guía del curso)
1. Copia de seguridad: `mysqldump` de la base de datos. Nunca ejecutes `cursoia.sql` sobre datos reales.
2. Aplicar el parche de la web, reiniciar el backend y cargar `database/consultas-sinteticas.sql` (ver `parche-web/APLICAR.md`).
3. `cd servicio_rag && python -m venv .venv && .venv\Scripts\activate` (Windows) o `source .venv/bin/activate`
   `pip install -r requirements.txt`
4. `python build_index.py`  → crea artefacto.faiss, fragmentos.json y meta.json (1 vez; repetir si cambian los documentos)
5. `set RAG_API_KEY=clave-de-prueba` (Windows) / `export RAG_API_KEY=...` y `uvicorn main:app --reload`
6. `python ../evaluacion/evaluar.py http://localhost:8000 clave-de-prueba --umbral 0.36`
7. Subir `servicio_rag/` a GitHub (con el artefacto, sin `modelo_cache/`) y desplegar en Render:
   Build `pip install -r requirements.txt && python -c "from comun import cargar_modelo; cargar_modelo()"`
   Start `uvicorn main:app --host 0.0.0.0 --port $PORT`   Variables: `RAG_API_KEY`, `RAG_UMBRAL`
8. El backend de la web usa `RAG_URL` y `RAG_API_KEY` en `backend/.env` (ver el parche).

Catálogo y pedidos
- Los SQL y el código están en `../parche-web/` (ver `APLICAR.md`).
- `python datos/generar_docs_articulos.py` crea `../conocimiento/catalogo_*.md` desde `datos/articulos.csv`, o desde MySQL con
  `--db --env RUTA/backend/.env` (necesita `pip install pymysql`). Después `python servicio_rag/build_index.py`.
  Para quitar el catálogo: borrar los `catalogo_*.md` y regenerar el índice.
- Probar con `python evaluacion/evaluar.py URL CLAVE datos/preguntas_prueba_catalogo.csv`
- Los pedidos NO se indexan: el backend los lee de la BD en cada consulta, solo los del cliente de la consulta.

Avisos
- El modelo de embeddings es el mismo al generar y al consultar. Si lo cambias, regenera el índice.
- No subas claves ni volcados con datos personales a GitHub.
- Las respuestas del chat y sus fuentes se basan exclusivamente en documentos oficiales. Las QA validadas pueden conservarse para evaluación, pero el endpoint `/buscar` no las devuelve ni las incorpora al contexto. El umbral calibrado localmente es 0.36; si Render define `RAG_UMBRAL`, poned el mismo valor. Se puede recalibrar con `evaluar.py URL CLAVE --umbral 0.36`.
