const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");

const src = path.join(__dirname, "src");
const dist = path.join(__dirname, "dist");
fs.rmSync(dist, { recursive: true, force: true });
fs.mkdirSync(path.join(dist, "assets"), { recursive: true });

// content hash in the file name makes assets safe to cache forever
const js = fs.readFileSync(path.join(src, "app.js"));
const name = `assets/app.${crypto.createHash("sha256").update(js).digest("hex").slice(0, 8)}.js`;
fs.writeFileSync(path.join(dist, name), js);

const html = fs.readFileSync(path.join(src, "index.html"), "utf8").replace("APP_JS", name);
fs.writeFileSync(path.join(dist, "index.html"), html);
fs.writeFileSync(path.join(dist, "version.txt"), `${process.env.GITHUB_SHA || "dev"}\n`);
