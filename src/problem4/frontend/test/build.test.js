const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

test("index.html points at a hashed asset that exists", () => {
  const dist = path.join(__dirname, "..", "dist");
  const html = fs.readFileSync(path.join(dist, "index.html"), "utf8");
  const [, asset] = html.match(/src="\/(assets\/app\.[0-9a-f]{8}\.js)"/);
  assert.ok(fs.existsSync(path.join(dist, asset)));
});
