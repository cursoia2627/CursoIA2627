const express = require("express");
const cors = require("cors");
const helmet = require("helmet");
const env = require("./config/env");
const swaggerUi = require("swagger-ui-express");
const swaggerSpec = require("./docs/swagger");
const clienteRoutes = require("./routes/cliente.routes");
const consultaRoutes = require("./routes/consulta.routes");
const avatarRoutes = require("./routes/avatar.routes");
const recomendacionRoutes = require("./routes/recomendacion.routes");
const authRoutes = require("./routes/auth.routes");
const articuloRoutes = require("./routes/articulo.routes");
const pedidoRoutes = require("./routes/pedido.routes");
const {
  requireAuth,
  requireRole,
  requireSelfOrAdmin,
} = require("./middleware/auth");
const { resolverIdioma } = require("./i18n/idiomas");
const {
  AppError,
  notFound,
  errorHandler,
} = require("./middleware/error-handler");
const app = express();
app.disable("x-powered-by");
app.use(
  helmet({
    crossOriginResourcePolicy: { policy: "cross-origin" },
    contentSecurityPolicy: {
      directives: {
        defaultSrc: ["'self'"],
        scriptSrc: ["'self'", "'unsafe-inline'"],
        styleSrc: ["'self'", "'unsafe-inline'"],
        imgSrc: ["'self'", "data:", "http://localhost:4000", "https:"],
        connectSrc: ["'self'", "http://localhost:4000", "https:"],
      },
    },
  }),
);
app.use(
  cors({
    credentials: true,
    origin(origin, callback) {
      if (
        !origin ||
        env.corsOrigins.includes("*") ||
        env.corsOrigins.includes(origin)
      )
        return callback(null, true);
      return callback(
        new AppError(
          403,
          "Origen no permitido por la política CORS.",
          "CORS_ORIGIN_DENIED",
        ),
      );
    },
  }),
);
app.use(express.json({ limit: "1mb" }));
app.get("/api/health", (req, res) => res.json({ status: "ok" }));
app.use("/api/auth", authRoutes);
app.use("/api", requireAuth);
app.use("/api", resolverIdioma);
app.use("/api/dashboard", requireRole("Administrador"));
app.get("/api/ia/status", (req, res) => {
  const { readAiConfig } = require("./config/ai");
  const c = readAiConfig();
  res.json({
    data: {
      enabled: c.mode === "gemini",
      provider: c.mode,
      companyKnowledgeConfigured: Boolean(c.knowledgeFile),
    },
  });
});
app.get("/api/docs.json", (req, res) => res.json(swaggerSpec));
app.use("/api/docs", swaggerUi.serve, swaggerUi.setup(swaggerSpec));
app.use("/api/clientes", clienteRoutes);
app.use("/api/consultas", consultaRoutes);
app.use("/api/clientes/:id/avatar", requireSelfOrAdmin(), avatarRoutes);
app.use("/api/recomendaciones", recomendacionRoutes);
app.use("/api/articulos", articuloRoutes);
app.use("/api/pedidos", pedidoRoutes);
app.use(notFound);
app.use(errorHandler);
module.exports = app;
