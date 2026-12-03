"""Genera el índice (artefacto) a partir de los documentos de la empresa.

Se ejecuta en el PC del equipo, una sola vez (y de nuevo cada vez que cambien
los documentos):

    python build_index.py

Lee:   ../../conocimiento/*.md          (documentos oficiales de la empresa)
       ../../conocimiento/qa_validadas.json (opcional: preguntas y respuestas buenas)
Crea:  artefacto.faiss   índice vectorial
       fragmentos.json   textos y origen de cada fragmento
       meta.json         modelo usado y fecha (la API lo comprueba al arrancar)
"""
import argparse
import glob
import json
import os
import re
from datetime import datetime, timezone

import faiss

from comun import MODELO, RUTA, vectorizar


def trocear_documento(ruta):
    """Divide un .md en fragmentos, uno por cada sección '## ...'."""
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    with open(ruta, encoding="utf-8") as f:
        texto = f.read().strip()

    m = re.match(r"#\s+(.+)", texto)
    titulo_doc = m.group(1).strip() if m else nombre
    secciones = re.split(r"^##\s+", texto, flags=re.MULTILINE)[1:]

    fragmentos = []
    for sec in secciones:
        titulo, _, cuerpo = sec.partition("\n")
        cuerpo = cuerpo.strip()
        if not cuerpo:
            continue
        fragmentos.append({
            "fuente": nombre,
            "tipo": "documento",
            "titulo": f"{titulo_doc} · {titulo.strip()}",
            # Lo que se muestra al LLM
            "texto": f"{titulo_doc} · {titulo.strip()}: {cuerpo}",
            # Lo que se convierte en vector
            "indexar": f"{titulo_doc}. {titulo.strip()}. {cuerpo}",
        })
    return fragmentos


def cargar_qa(ruta):
    """Preguntas y respuestas validadas de conversaciones reales (opcional).

    Se indexa el texto de la PREGUNTA y se devuelve la respuesta buena.
    """
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        items = json.load(f)
    fragmentos = []
    for i, it in enumerate(items):
        pregunta, respuesta = it["pregunta"].strip(), it["respuesta"].strip()
        fragmentos.append({
            "fuente": f"consulta_{it.get('id_consulta', i)}",
            "tipo": "conversacion",
            "titulo": pregunta,
            "texto": f"Pregunta frecuente: {pregunta} Respuesta validada: {respuesta}",
            "indexar": pregunta,
        })
    return fragmentos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conocimiento", default=os.path.join(RUTA, "..", "..", "conocimiento"))
    ap.add_argument("--salida", default=RUTA)
    args = ap.parse_args()

    fragmentos = []
    for ruta in sorted(glob.glob(os.path.join(args.conocimiento, "*.md"))):
        fragmentos += trocear_documento(ruta)
    fragmentos += cargar_qa(os.path.join(args.conocimiento, "qa_validadas.json"))

    if not fragmentos:
        raise SystemExit("No hay documentos en " + args.conocimiento)

    print(f"{len(fragmentos)} fragmentos. Generando embeddings con {MODELO} ...")
    matriz = vectorizar([f["indexar"] for f in fragmentos])

    indice = faiss.IndexFlatIP(matriz.shape[1])  # producto escalar = coseno
    indice.add(matriz)

    os.makedirs(args.salida, exist_ok=True)
    faiss.write_index(indice, os.path.join(args.salida, "artefacto.faiss"))
    for f in fragmentos:
        f.pop("indexar")
    with open(os.path.join(args.salida, "fragmentos.json"), "w", encoding="utf-8") as fh:
        json.dump(fragmentos, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(args.salida, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump({
            "modelo": MODELO,
            "dimension": int(matriz.shape[1]),
            "fragmentos": len(fragmentos),
            "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }, fh, indent=1)
    print("Artefacto guardado: artefacto.faiss, fragmentos.json y meta.json")


if __name__ == "__main__":
    main()
