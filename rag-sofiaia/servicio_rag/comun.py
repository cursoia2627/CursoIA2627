"""Código compartido por build_index.py y main.py.

Está en un único sitio para garantizar que el índice (documentos) y la API
(preguntas) usan EXACTAMENTE el mismo modelo de embeddings.
Si cambias MODELO, hay que regenerar el índice con build_index.py.
"""
import os

import numpy as np
from fastembed import TextEmbedding

# Modelo multilingüe (sirve para español). Ocupa unos 220 MB y corre en CPU.
MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

RUTA = os.path.dirname(os.path.abspath(__file__))
# El modelo se guarda dentro del proyecto para que Render lo descargue una vez,
# durante la construcción, y no en cada arranque.
CACHE = os.path.join(RUTA, "modelo_cache")

_modelo = None


def cargar_modelo():
    global _modelo
    if _modelo is None:
        _modelo = TextEmbedding(model_name=MODELO, cache_dir=CACHE)
    return _modelo


def vectorizar(textos):
    """Devuelve una matriz float32 (n, dim) con los vectores normalizados.

    Con vectores normalizados, el producto escalar equivale a la similitud
    del coseno: 1 = idénticos, cerca de 0 = nada que ver.
    """
    vectores = np.array(list(cargar_modelo().embed(textos)), dtype="float32")
    normas = np.linalg.norm(vectores, axis=1, keepdims=True)
    normas[normas == 0] = 1
    return vectores / normas
