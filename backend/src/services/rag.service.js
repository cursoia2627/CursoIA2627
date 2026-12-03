// Cliente del servicio RAG. Solo acepta fragmentos de documentos oficiales;
// las QA de conversaciones no se usan como contexto ni como fuentes del chat.
// Si el servicio no está configurado o falla, devuelve "sin contexto" y el asistente
// sigue respondiendo como antes (con el documento AI_KNOWLEDGE_FILE, si existe).

async function buscarContexto(pregunta, config, { fetchImpl = globalThis.fetch } = {}) {
  const vacio = (estado, detalle = {}) => ({
    hayContexto: false,
    contexto: "",
    fuentes: [],
    diagnostico: { estado, ...detalle },
  });
  if (!config.ragUrl) return vacio("url_no_configurada");
  try {
    const r = await fetchImpl(`${config.ragUrl}/buscar`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": config.ragApiKey },
      body: JSON.stringify({ pregunta: String(pregunta).slice(0, 500), k: 3 }),
      signal: AbortSignal.timeout(config.ragTimeoutMs),
    });
    if (!r.ok) return vacio("http_error", { status: r.status });
    const data = await r.json();
    if (!Array.isArray(data.fragmentos)) return vacio("respuesta_invalida");
    if (!data.hay_contexto) return vacio("sin_contexto");
    const documentos = data.fragmentos.filter(
      (fragmento) =>
        fragmento?.tipo === "documento" &&
        typeof fragmento.fuente === "string" &&
        typeof fragmento.texto === "string",
    );
    if (!documentos.length) {
      const tipos = [...new Set(data.fragmentos.map((item) => item?.tipo || "sin_tipo"))];
      return vacio("sin_documentos_oficiales", { tipos });
    }
    const contexto = documentos
      .map((fragmento) => `[${fragmento.fuente}] ${fragmento.texto}`)
      .join("\n\n");
    return {
      hayContexto: true,
      contexto: contexto.slice(0, 6000),
      fuentes: [...new Set(documentos.map((fragmento) => fragmento.fuente))].slice(0, 3),
      diagnostico: { estado: "ok", fragmentos: documentos.length },
    };
  } catch (error) {
    // No se registran la pregunta ni la respuesta; solo se continúa sin contexto.
    const estado =
      error?.name === "TimeoutError" || error?.name === "AbortError"
        ? "timeout"
        : "error_red";
    return vacio(estado);
  }
}

module.exports = { buscarContexto };
