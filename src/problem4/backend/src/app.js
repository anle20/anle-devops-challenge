const http = require("node:http");

function createApp({ version, corsOrigin }) {
  return http.createServer((req, res) => {
    const send = (status, body) => {
      const headers = { "content-type": "application/json" };
      if (corsOrigin) headers["access-control-allow-origin"] = corsOrigin;
      res.writeHead(status, headers);
      res.end(JSON.stringify(body));
    };
    if (req.url === "/healthz") return send(200, { status: "ok", version });
    if (req.url === "/api/hello") return send(200, { message: "hello" });
    return send(404, { error: "not found" });
  });
}

module.exports = { createApp };
