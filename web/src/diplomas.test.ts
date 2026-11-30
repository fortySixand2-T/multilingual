import { describe, it, expect } from "vitest";
import { diplomaOfId, isDiploma } from "./diplomas";

describe("diplomas", () => {
  it("knows the per-level diploma formats, not the CLB ones", () => {
    expect(isDiploma("delf")).toBe(true);
    expect(isDiploma("dele")).toBe(true);
    expect(isDiploma("tef")).toBe(false);
    expect(isDiploma(undefined)).toBe(false);
  });

  it("reads the diploma from a blueprint id, with or without a language prefix", () => {
    expect(diplomaOfId("delf-a1-1")).toBe("delf");
    expect(diplomaOfId("es-dele-a1-2")).toBe("dele");
    expect(diplomaOfId("mock-1")).toBeUndefined();
    expect(diplomaOfId("es-mock-1")).toBeUndefined();
  });
});
