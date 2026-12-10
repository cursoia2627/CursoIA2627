"""API del servicio RAG: recibe una pregunta y devuelve los fragmentos más parecidos.

No llama a ningún LLM: el chat sigue usando su LLM de siempre y solo añade el
contexto que devuelve esta API.

Arranque local:   uvicorn main:app --reload
Arranque Render:  uvicorn main:app --host 0.0.0.0 --port $PORT

Variables de entorno:
  RAG_API_KEY   clave que debe enviar el chat en la cabecera X-API-Key (OBLIGATORIA en Render)
  RAG_UMBRAL    relevancia mínima para aceptar un fragmento (por defecto 0.36)
"""
import gc
import json
import logging
import os
import re
import secrets
import unicodedata
from contextlib import asynccontextmanager

import faiss
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from comun import MODELO, RUTA, vectorizar

log = logging.getLogger("rag")
API_KEY = os.environ.get("RAG_API_KEY")
UMBRAL = float(os.environ.get("RAG_UMBRAL", "0.36"))

estado = {}

STOP_WORDS = {
    "a", "al", "algo", "como", "con", "de", "del", "donde", "el",
    "en", "es", "esta", "este", "la", "las", "lo", "los", "me",
    "mi", "no", "o", "por", "que", "se", "si", "su", "un", "una",
    "y", "yo", "quiero", "puedo", "puede", "cuanto", "cuantos",
}

SINONIMOS = {
    "abris": {"horario", "atencion"},
    "abrir": {"horario", "atencion"},
    "disponible": {"horario", "atencion"},
    "disponibles": {"horario", "atencion"},
    "estais": {"horario", "atencion"},
    "tarde": {"horario", "atencion"},
    "hora": {"horario"},
    "festivos": {"festivo"},
    "habiles": {"laborables", "plazo"},
    "tarda": {"plazo", "laborables"},
    "entrega": {"envio", "transporte"},
    "envio": {"transporte", "entrega"},
    "veo": {"consultar", "estado"},
    "va": {"seguimiento", "ubicacion"},
    "paquete": {"pedido", "seguimiento"},
    "arrepenti": {"cancelar", "anular"},
    "anularla": {"cancelar"},
    "salido": {"enviado", "pendiente"},
    "cambiar": {"cambio", "producto"},
    "talla": {"cambio", "producto"},
    "otra": {"sustituto", "cambio"},
    "email": {"correo"},
    "clave": {"contrasena", "recuperar"},
    "recuerdo": {"recuperar", "contrasena"},
    "caja": {"paquete"},
    "aplastada": {"danado", "incidencia"},
    "roto": {"danado", "incidencia"},
}

ALIAS_DOCUMENTOS = {
    "01_horario_atencion": "horario apertura abierto cierre tarde disponible festivo sabado domingo",
    "02_plazos_y_costes_de_envio": "plazo tardanza demora dias habiles laborables portes gastos transporte entrega envio gratis",
    "03_envios_internacionales": "extranjero fuera espana pais internacional entrega",
    "04_seguimiento_del_pedido": "rastrear seguimiento ubicar donde va paquete estado transporte",
    "05_cancelar_un_pedido": "anular arrepentirse desistir pendiente no enviado",
    "06_cambiar_la_direccion_de_envio": "calle domicilio direccion modificar cambiar pedido",
    "07_devoluciones": "devolver reembolso plazo dias naturales arrepentirse",
    "08_cambios_de_producto": "talla sustituir cambiar producto articulo reemplazo",
    "09_metodos_de_pago": "paypal tarjeta bizum pagar pago transferencia",
    "10_facturas": "email correo factura justificante recibo compra",
    "11_cuenta_y_contrasena": "clave acceso recuperar contrasena password iniciar sesion",
    "12_datos_personales_y_privacidad": "privacidad datos personales acceso eliminar derechos",
    "13_incidencias_con_pedidos": "caja aplastada roto roto danado averia equivocado incidencia reclamacion",
    "14_sobre_el_asistente_y_atencion_humana": "maquina bot humano empleado persona asistente hablar agente",
    "15_sugerencias_y_reclamaciones": "queja reclamacion sugerencia disconformidad atencion",
}


def tokens(texto):
    normalizado = unicodedata.normalize("NFKD", str(texto).lower())
    normalizado = "".join(c for c in normalizado if not unicodedata.combining(c))
    return {
        token for token in re.findall(r"[a-z0-9]+", normalizado)
        if token not in STOP_WORDS and len(token) > 1
    }


def relevancia_lexica(pregunta, fragmento):
    consulta = tokens(pregunta)
    ampliada = set(consulta)
    for token in consulta:
        ampliada.update(SINONIMOS.get(token, set()))
    fuente = fragmento.get("fuente", "")
    contenido = tokens(
        fragmento.get("titulo", "") + " " + fragmento.get("texto", "")
        + " " + ALIAS_DOCUMENTOS.get(fuente, "")
    )
    if not ampliada:
        return 0.0
    return len(ampliada & contenido) / len(ampliada)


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
    # Las respuestas del chat solo pueden apoyarse en documentación oficial.
    # Las QA validadas se conservan para evaluación, pero no son fuentes de respuesta.
    puntuaciones, posiciones = estado["indice"].search(
        vector, len(estado["fragmentos"])
    )

    documentos = []
    for puntuacion, i in zip(puntuaciones[0], posiciones[0]):
        if i == -1:
            continue
        f = estado["fragmentos"][int(i)]
        if f.get("tipo") != "documento":
            continue
        lexical = relevancia_lexica(consulta.pregunta, f)
        # La similitud semántica aporta recall; la coincidencia léxica y sus
        # sinónimos penalizan fragmentos fuera de tema sin añadir otro modelo.
        combinado = 0.55 * float(puntuacion) + 0.45 * lexical
        if combinado < umbral:
            continue
        resultado = {
            "fuente": f["fuente"],
            "tipo": f["tipo"],
            "titulo": f["titulo"],
            "texto": f["texto"],
            "puntuacion": round(combinado, 3),
            "similaridad": round(float(puntuacion), 3),
        }
        documentos.append(resultado)

    documentos.sort(key=lambda item: item["puntuacion"], reverse=True)

    # Ni el contexto ni las fuentes deben incluir consultas/respuestas previas.
    resultados = documentos[:consulta.k]
    fuentes = sorted({resultado["fuente"] for resultado in resultados})
    print(
        "RAG búsqueda: "
        f"hay_contexto={bool(resultados)} "
        f"fragmentos={len(resultados)} "
        f"fuentes={','.join(fuentes)}",
        flush=True,
    )

    return {
        "hay_contexto": bool(documentos),
        "fragmentos": resultados,
        "contexto": "\n\n".join(f"[{r['fuente']}] {r['texto']}" for r in resultados),
    }
