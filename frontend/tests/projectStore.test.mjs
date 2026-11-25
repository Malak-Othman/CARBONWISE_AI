import assert from "node:assert/strict";
import test from "node:test";
import {
  createLocalProject,
  listLocalProjects,
  LOCAL_PROJECTS_KEY,
} from "../src/projectStore.ts";

class MemoryStorage {
  values = new Map();

  getItem(key) {
    return this.values.get(key) ?? null;
  }

  setItem(key, value) {
    this.values.set(key, value);
  }
}

test("creates and reads a validated browser-local project", () => {
  const storage = new MemoryStorage();
  const project = createLocalProject(
    storage,
    { name: "  Sorbent screening  ", description: "  Initial research plan  " },
    "project-1",
    "2026-11-25T10:00:00.000Z",
  );

  assert.equal(project.name, "Sorbent screening");
  assert.equal(project.description, "Initial research plan");
  assert.deepEqual(listLocalProjects(storage), [project]);
});

test("rejects empty names, overlong values, and duplicate IDs", () => {
  const storage = new MemoryStorage();
  assert.throws(
    () => createLocalProject(storage, { name: "  ", description: "" }, "project-1"),
    /Project name must be/,
  );
  assert.throws(
    () => createLocalProject(storage, { name: "x".repeat(81), description: "" }, "project-1"),
    /Project name must be/,
  );

  createLocalProject(storage, { name: "Project A", description: "" }, "project-1");
  assert.throws(
    () => createLocalProject(storage, { name: "Project B", description: "" }, "project-1"),
    /already exists/,
  );
});

test("reports corrupt storage without replacing the saved value", () => {
  const storage = new MemoryStorage();
  storage.setItem(LOCAL_PROJECTS_KEY, "{not json");

  assert.throws(() => listLocalProjects(storage), /could not be parsed/);
  assert.equal(storage.getItem(LOCAL_PROJECTS_KEY), "{not json");
});

test("rejects malformed or duplicate persisted project records", () => {
  const storage = new MemoryStorage();
  const item = {
    id: "project-1",
    name: "Project A",
    description: "",
    createdAt: "2026-11-25T10:00:00.000Z",
    updatedAt: "2026-11-25T10:00:00.000Z",
  };
  storage.setItem(LOCAL_PROJECTS_KEY, JSON.stringify([item, item]));

  assert.throws(() => listLocalProjects(storage), /duplicate ID/);
});
