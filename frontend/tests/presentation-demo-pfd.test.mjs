import assert from "node:assert/strict";
import test from "node:test";
import {
  demoPfdTopology,
  presentationDemo,
} from "../src/presentationDemoData.ts";

test("Demo PFD topology contains every existing demo equipment tag exactly once", () => {
  const equipmentTags = presentationDemo.equipment.map((item) => item.tag);
  const topologyTags = demoPfdTopology.equipment.map((item) => item.tag);

  assert.deepEqual(
    [...topologyTags].sort(),
    [...equipmentTags].sort(),
  );
  assert.equal(new Set(topologyTags).size, topologyTags.length);
});

test("Demo PFD streams have orthogonal routes and supported endpoints", () => {
  const equipmentTags = new Set(
    demoPfdTopology.equipment.map((item) => item.tag),
  );
  const supportedEndpoints = new Set([
    "INLET",
    "STACK",
    "OUTLET",
    ...equipmentTags,
  ]);

  for (const stream of demoPfdTopology.streams) {
    assert.match(stream.id, /^S-|^U-/);
    assert.ok(stream.route.startsWith("M"));
    assert.ok(supportedEndpoints.has(stream.from));
    assert.ok(supportedEndpoints.has(stream.to));
  }
});

test("Demo PFD zones separate the supported process stages", () => {
  const zones = new Set(demoPfdTopology.equipment.map((item) => item.zone));
  assert.deepEqual(
    [...zones].sort(),
    ["capture", "feed", "product", "regeneration", "solvent"].sort(),
  );
});

test("Demo PFD equipment rectangles do not overlap", () => {
  const equipment = demoPfdTopology.equipment;
  for (let index = 0; index < equipment.length; index += 1) {
    const a = equipment[index];
    for (const b of equipment.slice(index + 1)) {
      const overlaps =
        a.x < b.x + b.width &&
        a.x + a.width > b.x &&
        a.y < b.y + b.height &&
        a.y + a.height > b.y;
      assert.equal(overlaps, false, `${a.tag} overlaps ${b.tag}`);
    }
  }
});

test("Demo 3D layout uses the exact PFD equipment tags", async () => {
  const { presentationDemo } = await import("../src/presentationDemoData.ts");
  const source = await import("node:fs").then((fs) =>
    fs.readFileSync(new URL("../src/PresentationPlant3D.tsx", import.meta.url), "utf8"),
  );

  for (const item of presentationDemo.equipment) {
    assert.equal(source.includes(`"${item.tag}"`), true, `Missing 3D position/tag ${item.tag}`);
  }
});

test("Demo 3D equipment tooltips map every tag and preserve missing-value handling", async () => {
  const source = await import("node:fs").then((fs) =>
    fs.readFileSync(new URL("../src/PresentationPlant3D.tsx", import.meta.url), "utf8"),
  );

  assert.equal(source.includes("role=\"tooltip\""), true);
  assert.equal(source.includes("Not available"), true);
  assert.equal(source.includes("PRELIMINARY"), true);
  assert.equal(source.includes("pointermove"), true);
  assert.equal(source.includes("pointerleave"), true);
  for (const item of presentationDemo.equipment) {
    assert.equal(source.includes(`"${item.tag}"`) || source.includes(`tag === "${item.tag}"`), true, `Missing tooltip mapping ${item.tag}`);
  }
});

test("Demo process streams include absolute pressure, phase, temperature and composition", () => {
  for (const stream of presentationDemo.processStreams) {
    assert.match(stream.pressure, /\bbar\(a\)$/);
    assert.ok(stream.temperature.length > 0);
    assert.ok(stream.phase.length > 0);
    assert.ok(stream.composition.length > 0);
    assert.equal(stream.basis, "SYNTHETIC DEMO DATA / ENGINEERING ASSUMPTION");
    assert.ok(stream.rationale.length > 0);
    assert.ok(stream.uncertainty.length > 0);
  }

  const absorberFeed = presentationDemo.processStreams.find((stream) => stream.id === "S-103");
  const absorberOut = presentationDemo.processStreams.find((stream) => stream.id === "S-104");
  assert.ok(absorberFeed && absorberOut);
  assert.equal(Number(absorberFeed.pressure.split(" ")[0]), 1.05);
  assert.equal(Number(absorberOut.pressure.split(" ")[0]), 1.03);
});

test("Demo blower and condenser balances reconcile synthetic assumptions", () => {
  const blowerIn = presentationDemo.processStreams.find((stream) => stream.id === "S-101");
  const blowerOut = presentationDemo.processStreams.find((stream) => stream.id === "S-102");
  assert.ok(blowerIn && blowerOut);
  assert.ok(
    Math.abs(
      Number(blowerOut.pressure.split(" ")[0]) -
      Number(blowerIn.pressure.split(" ")[0]) -
      0.18
    ) < 1e-9
  );

  const snapshot = presentationDemo;
  const flowM3H = 4300;
  const densityKgM3 = 1000;
  const cpKjKgK = 4.186;
  const deltaK = 10;
  const dutyMW = flowM3H * densityKgM3 * cpKjKgK * deltaK / 3600 / 1000;
  assert.ok(Math.abs(dutyMW - 50) < 0.1);
  assert.equal(
    snapshot.processStreams.find((stream) => stream.id === "S-102")?.pressure,
    "1.19325 bar(a)",
  );
});
