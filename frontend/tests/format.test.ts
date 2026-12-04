import { describe, expect, it } from "vitest";
import { textOn } from "../src/lib/format";

describe("textOn", () => {
  it("picks the readable text color", () => {
    expect(textOn("#F59E0B")).toBe("#0b0d10"); // amber
    expect(textOn("#1D4ED8")).toBe("#ffffff"); // dark blue
    expect(textOn("not-a-color")).toBe("#ffffff");
  });
});
