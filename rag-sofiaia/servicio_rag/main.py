"""API del servicio RAG: recibe una pregunta y devuelve los fragmentos más parecidos.

No llama a ningún LLM: el chat sigue usando su LLM de siempre y solo añade el
contexto que devuelve esta API.

Arranque local:   uvicorn main:app --reload
Arranque Render:  uvicorn main:app --host 0.0.0.0 --port $PORT

Variables de entorno:
  RAG_API_KEY   clave que debe enviar el chat en la cabecera X-API-Key (OBLIGATORIA en Render)
  RAG_UMBRAL    similitud mínima para aceptar un fragmento (por defecto 0.35)
"""
import gc
import json
import logging
import os
import secrets
from contextlib import asynccontextmanager

import faiss
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from comun import MODELO, RUTA, vectorizar

log = logging.getLogger("rag")
API_KEY = os.environ.get("RAG_API_KEY")
UMBRAL = float(os.environ.get("RAG_UMBRAL", "0.35"))

estado = {}


@asynccontextmanager
async def lifespan(app):
    with open(os.path.join(RUTA, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    if meta["modelo"] != MODELO:
        raise RuntimeError(
            f"El índice se generó con {meta['modelo']} y la API usa {MODELO}. "
            "Ejecuta de nuevo build_index.py."
        )
    # MMAP lee el índice desde disco sin cargar todo el bloque en RAM
    estado["indice"] = faiss.read_index(
        os.path.join(RUTA, "artefacto.faiss"), faiss.IO_FLAG_MMAP
    )
    with open(os.path.join(RUTA, "fragmentos.json"), encoding="utf-8") as f:
        estado["fragmentos"] = json.load(f)
    estado["meta"] = meta
    
    # Eliminamos cargar_modelo() de aquí: se cargará bajo demanda en la primera consulta
    gc.collect()

    if not API_KEY:
        log.warning("RAG_API_KEY no está definida: la API está abierta. Solo vale para pruebas locales.")
    yield


app = FastAPI(title="Servicio RAG de SofíaIA", lifespan=lifespan)


class Consulta(BaseModel):
    pregunta: str = Field(min_length=2, max_length=500)
    k: int = Field(default=3, ge=1, le=5)
    umbral: float | None = Field(default=None, ge=0, le=1)


def autorizar(clave):
    if API_KEY and not (clave and secrets.compare_digest(clave, API_KEY)):
        raise HTTPException(status_code=401, detail="Clave no válida")


@app.get("/salud")
def salud():
    return {"estado": "ok", "fragmentos": len(estado["fragmentos"]), "modelo": MODELO}


@app.post("/buscar")
def buscar(consulta: Consulta, x_api_key: str | None = Header(default=None)):
    autorizar(x_api_key)
    umbral = UMBRAL if consulta.umbral is None else consulta.umbral

    vector = vectorizar([consulta.pregunta])
    puntuaciones, posiciones = estado["indice"].search(vector, consulta.k)

    resultados = []
    for puntuacion, i in zip(puntuaciones[0], posiciones[0]):
        if i == -1 or puntuacion < umbral:
            continue
        f = estado["fragmentos"][int(i)]
        resultados.append({
            "fuente": f["fuente"],
            "tipo": f["tipo"],
            "titulo": f["titulo"],
            "texto": f["texto"],
            "puntuacion": round(float(puntuacion), 3),
        })

    return {
        "hay_contexto": bool(resultados),
        "fragmentos": resultados,
        "contexto": "\n\n".join(f"[{r['fuente']}] {r['texto']}" for r in resultados),
    }