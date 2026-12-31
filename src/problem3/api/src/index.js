const express = require("express");
const { Pool } = require("pg");
const Redis = require("ioredis");

const app = express();

const pool = new Pool({
  host: process.env.DB_HOST,
  user: "postgres",
  password: process.env.DB_PASSWORD,
  database: "postgres",
  port: 5432,
});

// An idle client dropped by Postgres emits "error"; unhandled, it kills the process.
pool.on("error", (err) => console.error("postgres:", err.message));

const redis = new Redis({ host: process.env.REDIS_HOST, port: 6379 });

app.get("/api/users", async (req, res) => {
  try {
    const db = await pool.connect();
    const result = await db.query("SELECT NOW()");
    db.release();

    await redis.set("last_call", Date.now());
    res.json({ ok: true, time: result.rows[0] });
  } catch (err) {
    console.error(err);
    res.status(500).json({ ok: false, error: err.message });
  }
});

// Liveness: the process is up
app.get("/status", (req, res) => {
  res.json({ status: "ok" });
});

// Readiness: the database is reachable
app.get("/ready", async (req, res) => {
  try {
    await pool.query("SELECT 1");
    res.json({ postgres: "up" });
  } catch (err) {
    console.error(err);
    res.status(503).json({ postgres: "down" });
  }
});

const server = app.listen(3000, () => console.log("API running on 3000"));

process.on("SIGTERM", () => {
  server.close(async () => {
    await pool.end();
    redis.disconnect();
    process.exit(0);
  });
});
