const test = require("node:test");
const assert = require("node:assert");
const { createApp } = require("../src/app");

test("healthz reports the version, unknown paths are 404", async (t) => {
  const server = createApp({ version: "abc" }).listen(0);
  t.after(() => server.close());
  const base = `http://127.0.0.1:${server.address().port}`;

  const health = await fetch(`${base}/healthz`);
  assert.deepStrictEqual(await health.json(), { status: "ok", version: "abc" });
  assert.strictEqual((await fetch(`${base}/nope`)).status, 404);
});
