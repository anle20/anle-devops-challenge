const fs = require("node:fs");
const path = require("node:path");
const { createApp } = require("./app");

// VERSION is written into the release package by CI
const versionFile = path.join(__dirname, "..", "VERSION");
const version = fs.existsSync(versionFile) ? fs.readFileSync(versionFile, "utf8").trim() : "dev";

const server = createApp({ version, corsOrigin: process.env.CORS_ORIGIN });
server.listen(Number(process.env.PORT || 3000));
process.on("SIGTERM", () => server.close(() => process.exit(0)));
