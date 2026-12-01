"""Evalúa el servicio RAG con las preguntas de datos/preguntas_prueba.csv.

Uso:
    python evaluar.py http://localhost:8000 [CLAVE] [archivo.csv]

El tercer argumento permite usar otro CSV, p. ej. ../datos/preguntas_prueba_catalogo.csv

Para cada pregunta comprueba que el primer fragmento devuelto viene del
documento esperado. Las preguntas con fuente_esperada=NINGUNA deben volver
SIN contexto (así el chat no se inventa nada).
Si falla mucho, ajusta RAG_UMBRAL o mejora los documentos.
"""
import csv
import os
import sys

import httpx

url = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
clave = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("RAG_API_KEY", "")
ruta = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos", "preguntas_prueba.csv")

ok = 0
total = 0
with open(ruta, encoding="utf-8") as f:
    for fila in csv.DictReader(f):
        total += 1
        r = httpx.post(f"{url}/buscar", json={"pregunta": fila["pregunta"], "k": 3},
                       headers={"X-API-Key": clave}, timeout=60)
        r.raise_for_status()
        datos = r.json()
        esperada = fila["fuente_esperada"]
        if esperada == "NINGUNA":
            acierto = not datos["hay_contexto"]
        else:
            acierto = datos["hay_contexto"] and datos["fragmentos"][0]["fuente"] == esperada
        ok += acierto
        mejor = datos["fragmentos"][0] if datos["fragmentos"] else None
        detalle = f'{mejor["fuente"]} ({mejor["puntuacion"]})' if mejor else "sin contexto"
        print(("OK  " if acierto else "FALLA"), fila["pregunta"][:55].ljust(55), "->", detalle)

print(f"\nAciertos: {ok}/{total}")
sys.exit(0 if ok / total >= 0.8 else 1)
