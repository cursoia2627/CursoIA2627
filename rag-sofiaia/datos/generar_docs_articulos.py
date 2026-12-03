"""Genera los documentos del catálogo a partir de la tabla de artículos.

Crea un archivo ../../conocimiento/catalogo_<categoria>.md por cada categoría, con una
sección '## Nombre del artículo' por artículo. Así build_index.py los indexa
igual que el resto de documentos.

Uso (desde la carpeta datos/):
    python generar_docs_articulos.py                  # lee articulos.csv
    python generar_docs_articulos.py --db --env RUTA/backend/.env
                                                      # lee la tabla articulos de MySQL con los mismos
                                                      # datos de conexión del backend (pip install pymysql)

Después, regenerar el índice:  cd ../servicio_rag && python build_index.py

Nota: el STOCK no se incluye (cambia cada día y el índice no se actualiza solo).
El precio sí; si cambian precios, hay que volver a ejecutar este script y build_index.py.
"""
import argparse
import csv
import os
import re
import unicodedata
from collections import defaultdict

AQUI = os.path.dirname(os.path.abspath(__file__))
DESTINO = os.path.join(AQUI, "..", "..", "conocimiento")


def leer_csv():
    with open(os.path.join(AQUI, "articulos.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cargar_env(ruta):
    """Lee un archivo .env sencillo (CLAVE=valor) sin dependencias."""
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                clave, _, valor = linea.partition("=")
                os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def leer_db():
    import pymysql  # solo hace falta en este modo
    ssl = None
    if os.environ.get("DB_SSL", "true") != "false":
        # Igual que el backend: sin DB_SSL_CA se cifra pero no se valida el certificado
        ssl = {"ca": os.environ["DB_SSL_CA"]} if os.environ.get("DB_SSL_CA") else {"ca": None}
    con = pymysql.connect(host=os.environ["DB_HOST"], port=int(os.environ.get("DB_PORT", 3306)),
                          user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
                          database=os.environ.get("DB_NAME", "cursoia"), charset="utf8mb4",
                          cursorclass=pymysql.cursors.DictCursor, ssl=ssl)
    with con.cursor() as cur:
        cur.execute("SELECT id_articulo, nombre, categoria, descripcion, precio, activo FROM articulos")
        return cur.fetchall()


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", action="store_true")
    ap.add_argument("--env", help="archivo .env del backend (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME)")
    args = ap.parse_args()
    if args.env:
        cargar_env(args.env)
    filas = leer_db() if args.db else leer_csv()

    por_categoria = defaultdict(list)
    for a in filas:
        if str(a["activo"]) in ("1", "True", "true"):
            por_categoria[a["categoria"]].append(a)

    # Borra solo los catalogo_*.md anteriores (así un artículo retirado desaparece)
    for f in os.listdir(DESTINO):
        if f.startswith("catalogo_") and f.endswith(".md"):
            os.remove(os.path.join(DESTINO, f))

    for categoria, articulos in por_categoria.items():
        lineas = [f"# Catálogo: {categoria}", ""]
        for a in articulos:
            precio = f"{float(a['precio']):.2f}".replace(".", ",")
            lineas += [f"## {a['nombre']}",
                       f"{a['descripcion']} Categoría: {categoria}. Precio: {precio} euros.", ""]
        ruta = os.path.join(DESTINO, f"catalogo_{slug(categoria)}.md")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lineas))
        print("Generado", os.path.basename(ruta), f"({len(articulos)} artículos)")


if __name__ == "__main__":
    main()
