"""Código compartido por build_index.py y main.py.

Está en un único sitio para garantizar que el índice (documentos) y la API
(preguntas) usan EXACTAMENTE el mismo modelo de embeddings.
Si cambias MODELO, hay que regenerar el índice con build_index.py.
"""
import gc
import os

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import numpy as np
from fastembed import TextEmbedding

MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

RUTA = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(RUTA, "modelo_cache")

_modelo = None


def cargar_modelo():
    global _modelo
    if _modelo is None:
        _modelo = TextEmbedding(
            model_name=MODELO,
            cache_dir=CACHE,
            threads=1,
        )
        gc.collect()
    return _modelo


def vectorizar(textos):
    vectores = np.array(list(cargar_modelo().embed(textos)), dtype="float32")
    normas = np.linalg.norm(vectores, axis=1, keepdims=True)
    normas[normas == 0] = 1
    return vectores / normas
