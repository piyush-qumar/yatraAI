const express = require("express");
const cors = require("cors");

const destinationRoutes = require("./routes/destination.routes");
const healthRoutes = require("./routes/health.routes");
const aiRoutes = require("./routes/ai.routes");

const app = express();

app.use((req, res, next) => {
  console.log("Incoming request:", req.method, req.url);
  next();
});

app.use(cors({ origin: (process.env.CORS_ORIGINS || "http://localhost:5173").split(",") }));
app.use(express.json());

app.get("/", (req, res) => {
  res.send("YatraAI Backend is running");
});

app.use("/api", healthRoutes);
app.use("/api/destinations", destinationRoutes);
app.use("/api/ai", aiRoutes);

module.exports = app;
