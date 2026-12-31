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
  max: Number(process.env.DB_POOL_MAX || 10),
  connectionTimeoutMillis: 2000,
  query_timeout: 3000,
  statement_timeout: 3000,
});

// An idle client dropped by Postgres emits "error"; unhandled, it kills the process.
pool.on("error", (err) => console.error("postgres:", err.message));

// Fail fast: Redis is not allowed to stall requests while it is down.
const redis = new Redis({
  host: process.env.REDIS_HOST,
  port: 6379,
  maxRetriesPerRequest: 1,
  commandTimeout: 500,
});
redis.on("error", (err) => console.error("redis:", err.message));

app.get("/api/users", async (req, res) => {
  try {
    // pool.query releases the client on both success and failure
    const result = await pool.query("SELECT NOW()");

    // best effort: last_call is bookkeeping, not part of the response
    redis.set("last_call", Date.now()).catch((err) => console.error("redis:", err.message));

    res.json({ ok: true, time: result.rows[0] });
  } catch (err) {
    console.error(err);
    res.status(500).json({ ok: false, error: "internal error" });
  }
});

// Liveness: the process is up
app.get("/status", (req, res) => {
  res.json({ status: "ok" });
});

// Readiness: dependencies are reachable. Only Postgres decides the status code.
app.get("/ready", async (req, res) => {
  const [db, cache] = await Promise.allSettled([pool.query("SELECT 1"), redis.ping()]);
  const state = (r) => (r.status === "fulfilled" ? "up" : "down");
  res.status(db.status === "fulfilled" ? 200 : 503).json({ postgres: state(db), redis: state(cache) });
});

const server = app.listen(3000, () => console.log("API running on 3000"));

process.on("SIGTERM", () => {
  server.close(async () => {
    await pool.end();
    redis.disconnect();
    process.exit(0);
  });
});
