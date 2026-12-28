// Load test for repeated blast-radius queries. Run it through docker compose:
//   docker compose run --rm k6
//   docker compose run --rm -e USERS=1 -e DURATION=20s k6
//   docker compose run --rm -e WRITE_EVERY=2 k6     (change the graph every 2 seconds)
import http from "k6/http";
import { check, sleep } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
const USERS = Number(__ENV.USERS || 20);
const DURATION = __ENV.DURATION || "20s";
const WRITE_EVERY = Number(__ENV.WRITE_EVERY || 0);
const NODES = 750;
const EDGES = 3500;
const HOT_NODES = 50; // people keep asking about the same few nodes

const scenarios = {
  readers: { executor: "constant-vus", vus: USERS, duration: DURATION, exec: "read" },
};
if (WRITE_EVERY > 0) {
  scenarios.writer = { executor: "constant-vus", vus: 1, duration: DURATION, exec: "write" };
}
export const options = {
  scenarios,
  setupTimeout: "60s",
  summaryTrendStats: ["med", "p(95)", "p(99)", "max"],
  thresholds: { checks: ["rate==1"], "http_req_duration{kind:read}": ["p(99)<10000"] },
};

// Same numbers on every run, so runs can be compared.
function random(seed) {
  let state = seed;
  return () => (state = (state * 48271) % 2147483647) / 2147483647;
}

function post(path, body, params) {
  return http.post(`${BASE_URL}${path}`, JSON.stringify(body), params);
}

export function setup() {
  const json = { headers: { "Content-Type": "application/json" } };
  const user = { username: "loadtest", password: "loadtest-only" };
  post("/auth/register", user, json);
  const token = http.post(`${BASE_URL}/auth/login`, user).json("access_token");
  const params = {
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
  };

  const next = random(42);
  const ids = [...Array(NODES).keys()].map((i) => `load-${i}`);
  const seen = new Set();
  const edges = [];
  while (edges.length < EDGES) {
    const x = Math.floor(next() * NODES);
    const y = Math.floor(next() * NODES);
    const [source, target] = [Math.max(x, y), Math.min(x, y)];
    if (x === y || seen.has(`${source}-${target}`)) continue;
    seen.add(`${source}-${target}`);
    edges.push({
      source_id: ids[source],
      target_id: ids[target],
      dependency_type: "depends_on",
    });
  }
  const nodes = ids.map((id) => ({ id, name: id, node_type: "service" }));
  const imported = post("/graph/import", { nodes, edges }, params);
  if (imported.status !== 201 && imported.status !== 409) {
    throw new Error(`Import failed with ${imported.status}. Use a fresh database, see docs.`);
  }
  return params;
}

export function read(params) {
  const node = `load-${Math.floor(Math.random() * HOT_NODES)}`;
  const response = post(
    "/simulation/cascading-failure",
    { failed_node_id: node },
    { ...params, tags: { kind: "read" } }
  );
  check(response, { "read is 200": (r) => r.status === 200 });
}

export function write(params) {
  const id = `write-${Date.now()}`;
  const response = post("/graph/nodes", { id, name: id, node_type: "service" }, params);
  check(response, { "write is 201": (r) => r.status === 201 });
  sleep(WRITE_EVERY);
}

export function handleSummary({ metrics }) {
  if (!metrics.iterations) return { stdout: "No requests were made. See the error above.\n" };
  const read = metrics["http_req_duration{kind:read}"].values;
  const seconds = parseFloat(DURATION);
  const ms = (value) => `${value.toFixed(1)} ms`;
  const requests = metrics.iterations.values.count;
  return {
    stdout:
      `users=${USERS} write_every=${WRITE_EVERY || "never"} ` +
      `p50=${ms(read.med)} p95=${ms(read["p(95)"])} p99=${ms(read["p(99)"])} ` +
      `max=${ms(read.max)} rate=${(requests / seconds).toFixed(0)}/s ` +
      `checks_failed=${metrics.checks.values.fails}\n`,
  };
}
