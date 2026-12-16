import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import TcfListening from "./TcfListening";
import { api, fetchAudioUrl } from "../api";

vi.mock("../api", () => ({
  api: { comprehensionSet: vi.fn(), examAnswers: vi.fn() },
  fetchAudioUrl: vi.fn(),
}));

// A fake <audio>: plays on demand; the test ends the current recording by hand.
let current: { onended: (() => void) | null; pause: () => void } | null = null;
class FakeAudio {
  onended: (() => void) | null = null;
  constructor(public src: string) {
    current = this;
  }
  play() {
    return Promise.resolve();
  }
  pause() {}
}
const endRecording = () => current?.onended?.();

const item = (n: number) => ({
  id: `tcf-co-0${n}`,
  skill: "listening" as const,
  title: `TCF · Question ${n}`,
  level: "tcf",
  time_limit_seconds: null,
  allow_replay: false,
  accent: "fr",
  audio_url: `/comprehension/audio/tcf-co-0${n}`,
  questions: [{ id: `tcf-co-0${n}.q1`, prompt: `Spoken question ${n}`, options: ["W", "X", "Y", "Z"] }],
});
const section = { skill: "listening" as const, time_limit_seconds: 2100, comprehension_set_ids: ["tcf-co-01", "tcf-co-02"] };

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("Audio", FakeAudio);
  vi.mocked(api.comprehensionSet).mockImplementation(async (id) => item(Number(id.slice(-1))));
  vi.mocked(fetchAudioUrl).mockImplementation(async (path) => `blob:${path}`);
  vi.mocked(api.examAnswers).mockResolvedValue({
    skill: "listening",
    clb: 6,
    score: 400,
    correct: 1,
    total: 2,
    results: [
      { set_id: "tcf-co-01", question_id: "tcf-co-01.q1", prompt: "Spoken question 1", correct: true, your_answer: "X", correct_answer: "X", explain: "", script: "Question 1.\nFemme : Bonjour." },
      { set_id: "tcf-co-02", question_id: "tcf-co-02.q1", prompt: "Spoken question 2", correct: false, your_answer: null, correct_answer: "Z", explain: "« … »", script: null },
    ],
  });
});

describe("TcfListening", () => {
  it("plays each recording once, hides the spoken question, never goes back, and grades on the server", async () => {
    const user = userEvent.setup();
    const onGraded = vi.fn();
    const t0 = Date.now();
    const clock = vi.spyOn(Date, "now").mockReturnValue(t0);
    render(<TcfListening attemptId={9} section={section} recorded={false} onGraded={onGraded} />);
    clock.mockReturnValue(t0 + 10_000); // the intro was read for 10 s
    await user.click(screen.getByRole("button", { name: "Start the listening test" }));

    await screen.findByText("Question 1 / 2");
    expect(screen.getByLabelText("time left").textContent).toContain("35:00"); // the clock starts full
    clock.mockRestore();
    expect(fetchAudioUrl).toHaveBeenCalledWith("/comprehension/audio/tcf-co-01");
    expect(screen.queryByText("Spoken question 1")).toBeNull(); // heard, not shown
    const next = screen.getByRole("button", { name: "Next question" });
    expect(next).toBeDisabled(); // the recording plays out first
    await user.click(screen.getByRole("radio", { name: /X/ }));
    endRecording();
    await user.click(await screen.findByRole("button", { name: "Next question" }));

    await screen.findByText("Question 2 / 2");
    expect(screen.queryByRole("button", { name: /previous|back/i })).toBeNull();
    expect(fetchAudioUrl).toHaveBeenCalledTimes(2); // one play per recording, no replays
    endRecording();
    await user.click(await screen.findByRole("button", { name: "Finish the test" }));

    expect(api.examAnswers).toHaveBeenCalledWith(9, "listening", { "tcf-co-01.q1": "X" });
    expect(await screen.findByText("400 / 699")).toBeTruthy();
    expect(screen.getByText(/1 \/ 2 correct · NCLC 6/)).toBeTruthy();
    expect(screen.getByText("Spoken question 2", { exact: false })).toBeTruthy(); // review shows it
    expect(onGraded).toHaveBeenCalled();
  });

  it("shows a recorded section instead of restarting it", () => {
    render(<TcfListening attemptId={9} section={section} recorded onGraded={() => {}} />);
    expect(screen.getByText("✓ Recorded.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Start the listening test" })).toBeNull();
  });
});
