"""Evalúa si el primer documento recuperado coincide con la fuente esperada.

Uso:
    python evaluar.py URL [CLAVE] [archivo.csv] [--umbral 0.45]
"""
import argparse
import csv
import os
import sys

import httpx

DIRECTORIO = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_PREDETERMINADO = os.path.join(
    DIRECTORIO, "..", "datos", "preguntas_prueba.csv"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://localhost:8000")
    parser.add_argument("clave", nargs="?", default=None)
    parser.add_argument("archivo", nargs="?", default=ARCHIVO_PREDETERMINADO)
    parser.add_argument(
        "--umbral",
        type=float,
        help="Similitud enviada a /buscar para probar un umbral sin reiniciar la API.",
    )
    args = parser.parse_args()
    url = args.url.rstrip("/")
    clave = args.clave or os.environ.get("RAG_API_KEY", "")

    ok = 0
    total = 0
    with open(args.archivo, encoding="utf-8", newline="") as stream:
        for fila in csv.DictReader(stream):
            total += 1
            payload = {"pregunta": fila["pregunta"], "k": 3}
            if args.umbral is not None:
                payload["umbral"] = args.umbral
            response = httpx.post(
                f"{url}/buscar",
                json=payload,
                headers={"X-API-Key": clave},
                timeout=60,
            )
            response.raise_for_status()
            datos = response.json()
            esperada = fila["fuente_esperada"]
            if esperada == "NINGUNA":
                acierto = not datos["hay_contexto"]
            else:
                acierto = (
                    datos["hay_contexto"]
                    and bool(datos["fragmentos"])
                    and datos["fragmentos"][0]["fuente"] == esperada
                )
            ok += int(acierto)
            mejor = datos["fragmentos"][0] if datos["fragmentos"] else None
            detalle = (
                f'{mejor["fuente"]} ({mejor["puntuacion"]})'
                if mejor
                else "sin contexto"
            )
            print(
                ("OK  " if acierto else "FALLA"),
                fila["pregunta"][:55].ljust(55),
                "->",
                detalle,
            )

    print(f"\nAciertos: {ok}/{total}")
    if args.umbral is not None:
        print(f"Umbral probado: {args.umbral}")
    sys.exit(0 if total and ok / total >= 0.8 else 1)


if __name__ == "__main__":
    main()
