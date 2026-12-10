const IDIOMAS = ["es", "fr", "en"];
const NOMBRES = { es: "español", fr: "francés", en: "inglés" };

function normalizar(valor, porDefecto = "es") {
  const idioma = String(valor || "").toLowerCase().slice(0, 2);
  return IDIOMAS.includes(idioma) ? idioma : porDefecto;
}

function resolverIdioma(req, _res, next) {
  const cabecera = normalizar(req.headers["x-idioma"], null);
  req.idioma = cabecera || normalizar(req.user?.idioma_pref);
  next();
}

module.exports = { IDIOMAS, NOMBRES, normalizar, resolverIdioma };
