import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer as createHttpServer } from "node:http";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { createServer as createViteServer, loadConfigFromFile } from "vite";

const frontendRoot = dirname(fileURLToPath(new URL("../vite.config.ts", import.meta.url)));
const configFile = join(frontendRoot, "vite.config.ts");
const expectedApiTarget = "http://127.0.0.1:8000";

async function loadDevelopmentConfig() {
  return loadConfigFromFile(
    { command: "serve", mode: "development" },
    configFile,
    frontendRoot,
    "silent",
  );
}

test("local Vite proxy rejects a backend target override", async () => {
  const previousCwd = process.cwd();
  const previousTarget = process.env.VITE_API_BASE_URL;
  process.chdir(frontendRoot);
  process.env.VITE_API_BASE_URL = "http://localhost:8001";

  try {
    await assert.rejects(loadDevelopmentConfig(), /VITE_API_BASE_URL must be http:\/\/127\.0\.0\.1:8000/);
  } finally {
    process.chdir(previousCwd);
    if (previousTarget === undefined) {
      delete process.env.VITE_API_BASE_URL;
    } else {
      process.env.VITE_API_BASE_URL = previousTarget;
    }
  }
});

test("Vite forwards the CSRF response and cookie through the configured API proxy", async () => {
  const previousCwd = process.cwd();
  const previousTarget = process.env.VITE_API_BASE_URL;
  process.chdir(frontendRoot);
  process.env.VITE_API_BASE_URL = expectedApiTarget;

  let vite;
  let backend;
  try {
    const loaded = await loadDevelopmentConfig();
    assert.ok(loaded);
    assert.equal(loaded.config.server.proxy["/api"].target, expectedApiTarget);

    backend = createHttpServer((request, response) => {
      assert.equal(request.url, "/api/auth/csrf");
      response.writeHead(200, {
        "content-type": "application/json",
        "set-cookie": "carbonwise_csrf=test-token; Path=/; HttpOnly; SameSite=lax",
      });
      response.end(JSON.stringify({ csrf_token: "test-token" }));
    });
    backend.listen(0, "127.0.0.1");
    await once(backend, "listening");
    const backendAddress = backend.address();

    vite = await createViteServer({
      ...loaded.config,
      configFile: false,
      server: {
        ...loaded.config.server,
        host: "127.0.0.1",
        port: 0,
        strictPort: false,
        proxy: {
          ...loaded.config.server.proxy,
          "/api": {
            ...loaded.config.server.proxy["/api"],
            target: `http://127.0.0.1:${backendAddress.port}`,
          },
        },
      },
    });
    await vite.listen();

    const address = vite.httpServer.address();
    const response = await fetch(`http://127.0.0.1:${address.port}/api/auth/csrf`);
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { csrf_token: "test-token" });
    assert.match(response.headers.get("set-cookie") ?? "", /carbonwise_csrf=test-token/);
  } finally {
    if (vite) {
      await vite.close();
    }
    if (backend?.listening) {
      await new Promise((resolve, reject) => {
        backend.close((error) => (error ? reject(error) : resolve()));
      });
    }
    process.chdir(previousCwd);
    if (previousTarget === undefined) {
      delete process.env.VITE_API_BASE_URL;
    } else {
      process.env.VITE_API_BASE_URL = previousTarget;
    }
  }
});
