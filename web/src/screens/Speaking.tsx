import { useEffect, useRef, useState } from "react";
import {
  SpeakingTopic,
  SpeechTurnResult,
  VocabCandidate,
  api,
  fetchAudioUrl,
  postSpeechOpener,
  postSpeechTurn,
} from "../api";
import { useSlowRate } from "../speed";
import { useLevel } from "../level";
import { useLanguage } from "../language";

type Turn = {
  transcript: string;
  reply_text: string;
  reply_audio_url: string | null;
  turn_id?: number;
  reply_en?: string | null;
};

export default function Speaking() {
  const { level } = useLevel();
  const { name } = useLanguage();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [mode, setMode] = useState<"examiner" | "conversation">("examiner");
  const [topics, setTopics] = useState<SpeakingTopic[]>([]);
  const [topic, setTopic] = useState<SpeakingTopic | null>(null);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // null = still checking; avoids flashing the "unavailable" message before the
  // status check resolves.
  const [available, setAvailable] = useState<boolean | null>(null);
  // One conversation = one session (topic = session; changing topic starts a new
  // one). The end-of-conversation vocab review is scoped to this id.
  const [sessionId, setSessionId] = useState(() => crypto.randomUUID());
  const [sessionTurns, setSessionTurns] = useState(0); // turns spoken *this* session
  // The learner's most recent *prior* conversation, to resurface its review words
  // if they left without reviewing. Refetched whenever a new session starts.
  const [priorSession, setPriorSession] = useState<string | null>(null);
  // Gate the examiner's opener on the initial history fetch resolving, so we never
  // fire an opener for a returning learner whose transcript is still loading.
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  // Sessions we've already asked the examiner to open, so the opener fires at most
  // once per conversation (survives re-renders / strict-mode double effects).
  const openedSessions = useRef<Set<string>>(new Set());
  // The level effect also runs on mount; skip resetting the session that first time
  // so restored history isn't wiped — only a genuine level *change* starts fresh.
  const firstLevel = useRef(true);

  useEffect(() => {
    api.speechHistory()
      .then((r) =>
        setTurns(
          r.turns.map((t) => ({
            transcript: t.transcript,
            reply_text: t.reply_text,
            reply_audio_url: t.reply_audio_url,
            turn_id: t.turn_id,
            reply_en: t.reply_en ?? null,
          }))
        )
      )
      .catch((e) => setError(e.message))
      .finally(() => setHistoryLoaded(true));
    // Preflight: don't let a learner grant a real mic permission and record
    // only to discover afterwards that speech isn't configured here (qa-540).
    api.speechStatus()
      .then((r) => setAvailable(r.available))
      .catch(() => setAvailable(true)); // fail open — don't block Record on a flaky check
  }, []);

  // Find the last conversation (excluding this fresh one) so we can offer to
  // resurface its review words. Cheap (no LLM); re-runs when the session changes
  // (e.g. after switching topics), so a just-abandoned conversation shows up.
  useEffect(() => {
    api.speechLastSession(sessionId)
      .then((r) => setPriorSession(r.session_id))
      .catch(() => setPriorSession(null));
  }, [sessionId]);

  // Load the authored topics for the current level; a picked topic is level-
  // specific, so drop it when the level changes. A genuine level change also starts
  // a fresh conversation (like picking a topic) so the panel doesn't keep showing —
  // or silently append to — the previous level's session.
  useEffect(() => {
    api.speakingTopics(level)
      .then((r) => setTopics(r.topics))
      .catch(() => setTopics([]));
    setTopic(null);
    if (firstLevel.current) {
      firstLevel.current = false;
      return;
    }
    resetSession();
  }, [level]);

  // The examiner opens the conversation itself, so a fresh session starts as a chat
  // instead of a cold "tap record" prompt. Fires once per session, only when there's
  // nothing to interrupt: an empty transcript, before the learner has spoken.
  useEffect(() => {
    if (!historyLoaded || available !== true) return;
    if (turns.length > 0 || sessionTurns > 0) return;
    if (openedSessions.current.has(sessionId)) return;
    openedSessions.current.add(sessionId);
    let cancelled = false;
    (async () => {
      try {
        const res = await postSpeechOpener(mode, topic?.id, sessionId);
        if (cancelled || res.over_budget || !res.reply_text) return;
        setTurns([
          {
            transcript: "",
            reply_text: res.reply_text,
            reply_audio_url: res.reply_audio_url ?? null,
            turn_id: res.turn_id,
          },
        ]);
        if (res.reply_audio_url) void autoplay(res.reply_audio_url);
      } catch {
        // Opener is best-effort — fall back to the empty-state hint, and allow a
        // retry the next time this session re-triggers.
        openedSessions.current.delete(sessionId);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [historyLoaded, available, sessionId, turns.length, sessionTurns, mode, topic?.id]);

  const upload = async (blob: Blob) => {
    setBusy(true);
    setError("");
    try {
      const res: SpeechTurnResult = await postSpeechTurn(blob, mode, topic?.id, sessionId);
      if (res.over_budget) {
        setError("You've reached today's speaking-practice limit. Try again tomorrow.");
        return;
      }
      setTurns((t) => [
        ...t,
        {
          transcript: res.transcript,
          reply_text: res.reply_text ?? "",
          reply_audio_url: res.reply_audio_url ?? null,
          turn_id: res.turn_id,
        },
      ]);
      setSessionTurns((n) => n + 1);
    } catch (e: any) {
      setError(
        e.status === 503 ? "Speaking practice isn't enabled on this server yet (no speech models configured)."
          : e.message
      );
    } finally {
      setBusy(false);
    }
  };

  const start = async () => {
    if (available === false) {
      setError("Speaking practice isn't enabled on this server yet (no speech models configured).");
      return;
    }
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      chunks.current = [];
      const mr = new MediaRecorder(stream);
      mr.ondataavailable = (e) => e.data.size > 0 && chunks.current.push(e.data);
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        void upload(new Blob(chunks.current, { type: mr.mimeType || "audio/webm" }));
      };
      recorder.current = mr;
      mr.start();
      setRecording(true);
    } catch {
      setError("Couldn't access the microphone. Check browser permissions.");
    }
  };

  const stop = () => {
    recorder.current?.stop();
    setRecording(false);
  };

  // Start a fresh conversation: new id, clean transcript panel, reset turn count.
  // Used when the topic or level changes so the vocab review that follows — and the
  // examiner's context — cover only this exchange.
  const resetSession = () => {
    setSessionId(crypto.randomUUID());
    setSessionTurns(0);
    setTurns([]);
    setError("");
  };

  // Topic = session: switching topics starts a fresh conversation.
  const pickTopic = (t: SpeakingTopic | null) => {
    setTopic(t);
    resetSession();
  };

  // Best-effort autoplay of the examiner's spoken opener. Browsers block autoplay
  // without a user gesture (e.g. on first page load) — then the text and Play
  // button are already on screen, so nothing is lost.
  const autoplay = async (url: string) => {
    try {
      const objUrl = await fetchAudioUrl(url);
      const audio = new Audio(objUrl);
      audio.preservesPitch = true;
      await audio.play();
    } catch {
      /* autoplay blocked or playback failed — the Play button remains */
    }
  };

  return (
    <div>
      <div className="btn-row" style={{ justifyContent: "space-between", alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Speaking</h1>
        <select className="text-input" style={{ width: "auto" }} value={mode} onChange={(e) => setMode(e.target.value as any)} disabled={recording || busy}>
          <option value="examiner">Examiner</option>
          <option value="conversation">Conversation</option>
        </select>
      </div>
      <p className="muted" style={{ marginTop: 6 }}>
        Speak in {name}; you'll get a transcript and a spoken reply. Feedback is on
        content and fluency — not pronunciation.
      </p>

      <TopicPicker
        topics={topics}
        topic={topic}
        onPick={pickTopic}
        disabled={recording || busy}
      />

      {/* Resurface the last conversation's review words if it was left unreviewed.
          Keyed by the prior session so it resets when that changes. */}
      {priorSession && priorSession !== sessionId && (
        <SessionReview
          key={`prior-${priorSession}`}
          sessionId={priorSession}
          visible
          dismissible
          label="+ Add vocab from your last conversation"
          blurb="Useful words from your last conversation — add any to your review deck."
        />
      )}

      <div className="stack" style={{ marginTop: 8 }}>
        {turns.map((t, i) => (
          <div key={i} className="stack">
            {/* Opener turns have no learner utterance (empty transcript) — show only
                the examiner card so the conversation starts with it speaking. */}
            {t.transcript && (
              <div className="card" style={{ background: "#eaf6ee" }}>
                <div className="muted" style={{ fontSize: 12 }}>You said</div>
                <div>{t.transcript}</div>
              </div>
            )}
            <div className="card">
              <div className="muted" style={{ fontSize: 12 }}>Examiner</div>
              <div>{t.reply_text}</div>
              {/* Nothing to translate for a blank examiner reply — don't offer a
                  button that can only ever come back empty. */}
              {t.reply_text?.trim() && (
                <Subtitle
                  turnId={t.turn_id}
                  replyEn={t.reply_en}
                  onTranslated={(en) =>
                    setTurns((prev) =>
                      prev.map((x, xi) => (xi === i ? { ...x, reply_en: en } : x))
                    )
                  }
                />
              )}
              {t.reply_audio_url && <PlayButton url={t.reply_audio_url} />}
            </div>
          </div>
        ))}
        {turns.length === 0 && (
          <div className="card center muted">
            {topic
              ? `Tap record and start responding to "${topic.title}" above.`
              : `Tap record and say hello in ${name} to get started.`}
          </div>
        )}
      </div>

      {/* Keyed by session so it fully resets when the topic (session) changes. */}
      <SessionReview
        key={sessionId}
        sessionId={sessionId}
        visible={sessionTurns > 0}
        label="✓ Finish & review words"
        blurb="From this conversation — add any to your review deck."
      />

      {available === false && (
        <div className="feedback no" style={{ marginTop: 14 }}>
          Speaking practice isn't enabled on this server yet (no speech models configured).
        </div>
      )}
      {error && <div className="feedback no" style={{ marginTop: 14 }}>{error}</div>}

      <div className="center" style={{ marginTop: 18 }}>
        {busy ? (
          <button className="btn" disabled>Transcribing…</button>
        ) : recording ? (
          <button className="btn" style={{ background: "var(--coral)", boxShadow: "0 4px 0 #b23c28" }} onClick={stop}>
            ◼ Stop &amp; send
          </button>
        ) : (
          <button className="btn" onClick={start} disabled={available === false}>🎙 Record</button>
        )}
      </div>
    </div>
  );
}

// Confirm-to-add vocab review over one speaking session's transcript. Used two
// ways: the end-of-conversation debrief for the *current* session ("Finish &
// review words"), and a resurface nudge for the learner's *last* conversation if
// they skipped it. Never auto-seeds — the review deck stays the learner's own.
function SessionReview({
  sessionId,
  visible,
  label,
  blurb,
  dismissible = false,
}: {
  sessionId: string;
  visible: boolean;
  label: string;
  blurb: string;
  dismissible?: boolean;
}) {
  const [phase, setPhase] = useState<"idle" | "loading" | "done">("idle");
  const [candidates, setCandidates] = useState<VocabCandidate[]>([]);
  const [newWords, setNewWords] = useState<string[]>([]);
  const [overBudget, setOverBudget] = useState(false);
  const [added, setAdded] = useState<Record<string, boolean>>({});
  // Rich-tier words (Slice 3c): "adding" | "added" | "limit" | "error" per word.
  const [addedNew, setAddedNew] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [dismissed, setDismissed] = useState(false);

  if (!visible || dismissed) return null;

  const finish = async () => {
    setPhase("loading");
    setError("");
    try {
      const res = await api.speechVocabReview(sessionId);
      setCandidates(res.candidates);
      setNewWords(res.new_words ?? []);
      setOverBudget(!!res.over_budget);
      setPhase("done");
    } catch (e: any) {
      setError(e.message || "Couldn't fetch review words.");
      setPhase("idle");
    }
  };

  const add = async (key: string) => {
    setAdded((a) => ({ ...a, [key]: true })); // optimistic; idempotent server-side
    try {
      await api.addToReview(key);
    } catch {
      setAdded((a) => ({ ...a, [key]: false }));
    }
  };

  // Rich tier: enrich a spoken word and add it to the personal deck in one click.
  const addNew = async (word: string) => {
    setAddedNew((a) => ({ ...a, [word]: "adding" }));
    try {
      const res = await api.personalAddFromWord(word);
      setAddedNew((a) => ({ ...a, [word]: res.over_budget ? "limit" : "added" }));
    } catch {
      setAddedNew((a) => ({ ...a, [word]: "error" }));
    }
  };

  if (phase === "idle") {
    return (
      <div className="center" style={{ marginTop: 14 }}>
        <button className="btn secondary" onClick={finish}>
          {label}
        </button>
        {dismissible && (
          <button className="link-btn" style={{ marginLeft: 10 }} onClick={() => setDismissed(true)}>
            Not now
          </button>
        )}
        {error && <div className="feedback no" style={{ marginTop: 10 }}>{error}</div>}
      </div>
    );
  }

  if (phase === "loading") {
    return (
      <div className="card center muted" style={{ marginTop: 14 }}>
        Picking out words to review…
      </div>
    );
  }

  if (overBudget) {
    return (
      <div className="card center muted" style={{ marginTop: 14 }}>
        You've reached today's speaking-practice limit. Come back tomorrow to review these words.
      </div>
    );
  }

  if (candidates.length === 0 && newWords.length === 0) {
    return (
      <div className="card center muted" style={{ marginTop: 14 }}>
        No new words to review — nice work!
      </div>
    );
  }

  const allAdded = candidates.every((c) => added[c.card_key]);
  const newLabel = (word: string) => {
    switch (addedNew[word]) {
      case "added":
        return "✓ ";
      case "adding":
        return "… ";
      case "limit":
        return "⏳ ";
      case "error":
        return "⚠ ";
      default:
        return "+ ";
    }
  };
  return (
    <div className="card" style={{ marginTop: 14 }}>
      {candidates.length > 0 && (
        <>
          <div style={{ fontWeight: 700 }}>Words to review</div>
          <div className="muted" style={{ fontSize: 13, margin: "2px 0 10px" }}>
            {blurb}
          </div>
          <div className="btn-row" style={{ flexWrap: "wrap", gap: 8 }}>
            {candidates.map((c) => (
              <button
                key={c.card_key}
                className={`btn ${added[c.card_key] ? "" : "secondary"}`}
                onClick={() => add(c.card_key)}
                disabled={added[c.card_key]}
                title={`${c.en} · ${c.level.toUpperCase()}`}
              >
                {added[c.card_key] ? "✓ " : "+ "}
                {c.fr}
              </button>
            ))}
          </div>
          {!allAdded && (
            <button
              className="link-btn"
              style={{ marginTop: 10 }}
              onClick={() => candidates.forEach((c) => !added[c.card_key] && add(c.card_key))}
            >
              Add all
            </button>
          )}
        </>
      )}

      {newWords.length > 0 && (
        <div style={{ marginTop: candidates.length > 0 ? 16 : 0 }}>
          <div style={{ fontWeight: 700 }}>New words for your deck</div>
          <div className="muted" style={{ fontSize: 13, margin: "2px 0 10px" }}>
            Words you used that aren't in the bank yet — add one to look it up and start
            reviewing it.
          </div>
          <div className="btn-row" style={{ flexWrap: "wrap", gap: 8 }}>
            {newWords.map((w) => (
              <button
                key={w}
                className={`btn ${addedNew[w] === "added" ? "" : "secondary"}`}
                onClick={() => addNew(w)}
                disabled={addedNew[w] === "adding" || addedNew[w] === "added"}
                title={
                  addedNew[w] === "limit"
                    ? "Daily word-lookup limit reached"
                    : addedNew[w] === "error"
                      ? "Couldn't add — try again"
                      : "Add to my deck"
                }
              >
                {newLabel(w)}
                {w}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// Lets the learner pick an authored TEF topic to develop. Nothing picked = free
// conversation. When one is picked, its task card stays visible while they speak.
function TopicPicker({
  topics,
  topic,
  onPick,
  disabled,
}: {
  topics: SpeakingTopic[];
  topic: SpeakingTopic | null;
  onPick: (t: SpeakingTopic | null) => void;
  disabled: boolean;
}) {
  if (topics.length === 0) return null;

  if (topic) {
    return (
      <div className="card" style={{ marginTop: 12, borderLeft: "4px solid var(--accent, #2e7d5b)" }}>
        <div className="btn-row" style={{ justifyContent: "space-between", alignItems: "baseline" }}>
          <div className="muted" style={{ fontSize: 12 }}>
            {topic.section === "C" ? "Conversation" : `Topic · Section ${topic.section}`}
          </div>
          <button className="link-btn" onClick={() => onPick(null)} disabled={disabled}>
            Change topic
          </button>
        </div>
        <div style={{ fontWeight: 700, marginTop: 2 }}>{topic.title}</div>
        <div style={{ whiteSpace: "pre-line", marginTop: 4 }}>{topic.prompt}</div>
        {topic.prompt_en && (
          <div className="muted" style={{ fontSize: 13, marginTop: 4, fontStyle: "italic" }}>
            {topic.prompt_en}
          </div>
        )}
        {/* Clues in English where they're authored (a1/a2): a beginner can't read a
            French hint about what to say next — that's the thing they're learning. */}
        {(topic.points_en?.length ?? 0) > 0 ? (
          <>
            <div className="muted" style={{ fontSize: 12, marginTop: 8, fontWeight: 600 }}>
              What you could say
            </div>
            <ul style={{ fontSize: 13, marginTop: 4, paddingLeft: 18 }}>
              {topic.points_en!.map((p, i) => (
                <li key={i} style={{ marginBottom: 2 }}>{p}</li>
              ))}
            </ul>
          </>
        ) : (
          topic.points.length > 0 && (
            <ul className="muted" style={{ fontSize: 13, marginTop: 8, paddingLeft: 18 }}>
              {topic.points.map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          )
        )}
      </div>
    );
  }

  return (
    <div className="card" style={{ marginTop: 12 }}>
      <div className="muted" style={{ fontSize: 12, marginBottom: 8 }}>
        Pick a topic to develop, or just start talking for a free conversation.
      </div>
      <div className="btn-row" style={{ flexWrap: "wrap", gap: 8 }}>
        {topics.map((t) => (
          <button
            key={t.id}
            className="btn secondary"
            style={{ textAlign: "left" }}
            onClick={() => onPick(t)}
            disabled={disabled}
            title={t.prompt}
          >
            <span className="muted" style={{ fontSize: 11 }}>
              {t.section === "C" ? "Conversation" : `Section ${t.section}`}
            </span>
            <br />
            {t.title}
          </button>
        ))}
      </div>
    </div>
  );
}

function PlayButton({ url }: { url: string }) {
  const [loading, setLoading] = useState(false);
  const { slowRate } = useSlowRate();
  const play = async (rate: number) => {
    setLoading(true);
    try {
      const objUrl = await fetchAudioUrl(url);
      const audio = new Audio(objUrl);
      // Time-stretch instead of pitch-shifting so the slow replay stays natural.
      audio.preservesPitch = true;
      audio.playbackRate = rate;
      await audio.play();
    } catch {
      /* ignore playback errors */
    } finally {
      setLoading(false);
    }
  };
  return (
    <>
      <button
        className="btn secondary"
        style={{ marginTop: 10 }}
        onClick={() => play(1)}
        disabled={loading}
      >
        {loading ? "…" : "🔊 Play reply"}
      </button>
      <button
        className="btn secondary"
        style={{ marginTop: 10 }}
        onClick={() => play(slowRate)}
        disabled={loading}
        aria-label="Play reply slowly"
        title="Play reply slowly"
      >
        🐢
      </button>
    </>
  );
}

// On-demand English for one examiner line. Subtitles are opt-in per turn rather
// than always-on: translating every reply would double the LLM work on the
// slowest interaction in the app. Once fetched the server caches it on the turn,
// so re-opening a conversation shows it immediately and costs nothing.
function Subtitle({
  turnId,
  replyEn,
  onTranslated,
}: {
  turnId?: number;
  replyEn?: string | null;
  onTranslated: (en: string) => void;
}) {
  const [shown, setShown] = useState(Boolean(replyEn));
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState("");

  // A turn that arrived already translated (history, or a canned opener) shows
  // its English without anyone pressing anything.
  useEffect(() => {
    if (replyEn) setShown(true);
  }, [replyEn]);

  if (turnId === undefined) return null;

  const reveal = async () => {
    if (replyEn) return setShown(true);
    setLoading(true);
    setFailed("");
    try {
      const r = await api.speechTranslate(turnId);
      if (r.over_budget) setFailed("Daily speaking budget reached — no English right now.");
      else if (!r.reply_en) setFailed("Nothing to translate for this turn.");
      else {
        onTranslated(r.reply_en);
        setShown(true);
      }
    } catch {
      setFailed("Couldn't load the English just now.");
    } finally {
      setLoading(false);
    }
  };

  if (shown && replyEn) {
    return (
      <div style={{ marginTop: 4 }}>
        <div className="muted" style={{ fontSize: 13, fontStyle: "italic" }}>{replyEn}</div>
        <button className="link-btn" style={{ fontSize: 12 }} onClick={() => setShown(false)}>
          Hide English
        </button>
      </div>
    );
  }
  return (
    <div style={{ marginTop: 4 }}>
      <button className="link-btn" style={{ fontSize: 12 }} onClick={reveal} disabled={loading}>
        {loading ? "Translating…" : "Show English"}
      </button>
      {failed && (
        <div className="muted" style={{ fontSize: 12 }}>{failed}</div>
      )}
    </div>
  );
}
