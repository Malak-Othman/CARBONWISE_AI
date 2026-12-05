import assert from "node:assert/strict";
import test from "node:test";
import { createPresentationDemoXlsx } from "../src/presentationDemoReport.ts";

test("demo Excel report is a valid uncompressed OOXML workbook with centralized demo sheets", () => {
  const bytes = new Uint8Array(createPresentationDemoXlsx());
  const view = new DataView(bytes.buffer);
  assert.equal(view.getUint32(0, true), 0x04034b50);

  const files = new Map();
  const decoder = new TextDecoder();
  let offset = 0;
  while (offset + 30 <= bytes.length && view.getUint32(offset, true) === 0x04034b50) {
    const compression = view.getUint16(offset + 8, true);
    const size = view.getUint32(offset + 18, true);
    const nameLength = view.getUint16(offset + 26, true);
    const extraLength = view.getUint16(offset + 28, true);
    assert.equal(compression, 0);
    const nameStart = offset + 30;
    const dataStart = nameStart + nameLength + extraLength;
    const name = decoder.decode(bytes.subarray(nameStart, nameStart + nameLength));
    files.set(name, decoder.decode(bytes.subarray(dataStart, dataStart + size)));
    offset = dataStart + size;
  }

  assert.ok(files.has("[Content_Types].xml"));
  assert.ok(files.has("xl/workbook.xml"));
  assert.match(files.get("xl/workbook.xml"), /Executive Summary/);
  assert.match(files.get("xl/workbook.xml"), /Design Basis/);
  assert.match(files.get("xl/workbook.xml"), /Equipment/);
  assert.match(files.get("xl/workbook.xml"), /Scenarios/);
  assert.match(files.get("xl/workbook.xml"), /Environmental/);
  assert.match(files.get("xl/worksheets/sheet1.xml"), /DEMONSTRATION DATA/);
  assert.match(files.get("xl/worksheets/sheet1.xml"), /1245600/);
});
