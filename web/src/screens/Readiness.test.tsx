import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Readiness from "./Readiness";
import { api } from "../api";
import { FRENCH } from "../language";

vi.mock("../api", () => ({ api: { readiness: vi.fn() } }));

let language = FRENCH;
vi.mock("../language", async (orig) => ({
  ...(await orig<typeof import("../language")>()),
  useLanguage: () => language,
}));

// A bare pass of one mock (best 7), then a 0 (latest 1): the best-of headline stays 7.
const data = {
  attempts: 2,
  per_skill: { reading: { best: 7, recent: 1, trend: [7, 1] } },
  overall: 7,
  target_met: true,
  weakest_skill: "reading",
  target_clb: 7,
};

describe("Readiness", () => {
  it("shows the CLB goal verdict in the French app", async () => {
    language = FRENCH;
    vi.mocked(api.readiness).mockResolvedValue(data);
    render(<MemoryRouter><Readiness /></MemoryRouter>);
    expect(await screen.findByText(/On target/)).toBeInTheDocument();
  });

  it("explains the Band scale and has no 'on target' verdict in the DELE app (QA 1281)", async () => {
    language = { ...FRENCH, code: "es", ui: { ...FRENCH.ui, exam: "DELE", scale: "Band", goal_label: "" } };
    vi.mocked(api.readiness).mockResolvedValue(data);
    render(<MemoryRouter><Readiness /></MemoryRouter>);
    expect(await screen.findByText(/1–12 scale/)).toBeInTheDocument();
    expect(screen.queryByText(/On target/)).toBeNull();
    expect(screen.queryByText(/goal/)).toBeNull();
    expect(screen.getByText(/recent 1/)).toBeInTheDocument();
  });
});
