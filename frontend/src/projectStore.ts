export interface ProjectStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export interface LocalProject {
  id: string;
  name: string;
  description: string;
  createdAt: string;
  updatedAt: string;
}

export const LOCAL_PROJECTS_KEY = "carbonwise.local-projects.v1";
export const MAX_PROJECT_NAME_LENGTH = 80;
export const MAX_PROJECT_DESCRIPTION_LENGTH = 600;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isIsoTimestamp(value: unknown): value is string {
  return (
    typeof value === "string" &&
    Number.isFinite(Date.parse(value)) &&
    new Date(value).toISOString() === value
  );
}

function validateProjectList(value: unknown): LocalProject[] {
  if (!Array.isArray(value)) {
    throw new Error("Saved project data is invalid: expected a list.");
  }

  const ids = new Set<string>();
  const projects = value.map((item, index): LocalProject => {
    if (
      !isRecord(item) ||
      typeof item.id !== "string" ||
      item.id.trim().length === 0 ||
      typeof item.name !== "string" ||
      item.name.trim().length === 0 ||
      item.name.length > MAX_PROJECT_NAME_LENGTH ||
      typeof item.description !== "string" ||
      item.description.length > MAX_PROJECT_DESCRIPTION_LENGTH ||
      !isIsoTimestamp(item.createdAt) ||
      !isIsoTimestamp(item.updatedAt)
    ) {
      throw new Error(`Saved project data is invalid at item ${index + 1}.`);
    }

    if (ids.has(item.id)) {
      throw new Error(`Saved project data contains duplicate ID ${item.id}.`);
    }
    ids.add(item.id);

    return {
      id: item.id,
      name: item.name,
      description: item.description,
      createdAt: item.createdAt,
      updatedAt: item.updatedAt,
    };
  });

  return projects.sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
}

export function listLocalProjects(storage: ProjectStorage): LocalProject[] {
  const saved = storage.getItem(LOCAL_PROJECTS_KEY);
  if (saved === null) {
    return [];
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(saved);
  } catch {
    throw new Error("Saved project data could not be parsed. It was not overwritten.");
  }

  return validateProjectList(parsed);
}

export function createLocalProject(
  storage: ProjectStorage,
  input: { name: string; description: string },
  id: string,
  now: string = new Date().toISOString(),
): LocalProject {
  const name = input.name.trim();
  const description = input.description.trim();

  if (name.length === 0 || name.length > MAX_PROJECT_NAME_LENGTH) {
    throw new Error(`Project name must be between 1 and ${MAX_PROJECT_NAME_LENGTH} characters.`);
  }
  if (description.length > MAX_PROJECT_DESCRIPTION_LENGTH) {
    throw new Error(
      `Project description must be no longer than ${MAX_PROJECT_DESCRIPTION_LENGTH} characters.`,
    );
  }
  if (id.trim().length === 0 || !isIsoTimestamp(now)) {
    throw new Error("A valid project ID and timestamp are required.");
  }

  const projects = listLocalProjects(storage);
  if (projects.some((project) => project.id === id)) {
    throw new Error(`Project ID ${id} already exists.`);
  }

  const project: LocalProject = {
    id,
    name,
    description,
    createdAt: now,
    updatedAt: now,
  };
  storage.setItem(LOCAL_PROJECTS_KEY, JSON.stringify([project, ...projects]));
  return project;
}
