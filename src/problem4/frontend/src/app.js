// config.json is written per environment at deploy time, so one build serves all of them
fetch("/config.json", { cache: "no-store" })
  .then((r) => r.json())
  .then(({ apiUrl }) => fetch(`${apiUrl}/api/hello`))
  .then((r) => r.json())
  .then(({ message }) => (document.getElementById("out").textContent = message))
  .catch(() => (document.getElementById("out").textContent = "API unavailable"));
