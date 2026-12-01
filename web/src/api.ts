// Thin typed client over the FastAPI backend. JWT lives in localStorage.
const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "/api";
const TOKEN_KEY = "tef_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t: string | null) {
  if (t) localStorage.setItem(TOKEN_KEY, t);
  else localStorage.removeItem(TOKEN_KEY);
}

// A 401 on an *authenticated* request means the session is dead (expired/invalid JWT
// — every 7-day token eventually hits this). Clear it and signal the app to fall back
// to login, instead of leaving a broken shell stuck on "invalid or expired token"
// (qa-466). AuthProvider listens for this event.
function onUnauthorized() {
  setToken(null);
  window.dispatchEvent(new Event("tef:unauthorized"));
}

// FastAPI returns 422 validation errors as `detail: [{loc, msg, type}]`. Render those as
// a readable sentence instead of dumping raw JSON at the user (the backend's min/max/range
// checks all land here).
function readableError(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((e: any) => {
        if (!e?.msg) return null;
        const field = Array.isArray(e.loc) ? e.loc[e.loc.length - 1] : undefined;
        return field && field !== "body" ? `${field}: ${e.msg}` : e.msg;
      })
      .filter(Boolean);
    if (msgs.length) return msgs.join("; ");
  }
  return fallback;
}

async function errorFrom(res: Response): Promise<ApiError> {
  let detail: unknown = res.statusText;
  try {
    detail = (await res.json()).detail ?? detail;
  } catch {
    /* non-JSON error */
  }
  return new ApiError(res.status, readableError(detail, res.statusText));
}

async function req<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${BASE}${path}`, { ...opts, headers: { ...headers, ...(opts.headers || {}) } });
  if (!res.ok) {
    if (res.status === 401 && token) onUnauthorized();
    throw await errorFrom(res);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

// Audio is auth-protected, and <audio src> can't send the Bearer header —
// so fetch the bytes with auth and hand back an object URL.
export async function fetchAudioUrl(path: string): Promise<string> {
  const token = getToken();
  const res = await fetch(`${BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    if (res.status === 401 && token) onUnauthorized();
    throw new ApiError(res.status, "audio fetch failed");
  }
  return URL.createObjectURL(await res.blob());
}

export type SpeechTurnResult = {
  turn_id?: number;
  over_budget: boolean;
  transcript: string;
  reply_text?: string;
  reply_audio_url?: string | null;
  provider?: string;
  model?: string;
};
export type SpeechHistoryTurn = {
  turn_id: number;
  mode: string;
  transcript: string;
  reply_text: string;
  reply_audio_url: string | null;
  // Set only once the learner has asked for the subtitle (or for a canned
  // opener, whose English is authored) — subtitles are on demand.
  reply_en?: string | null;
};
export type SpeakingTopic = {
  id: string;
  // "A"/"B" are the TEF Expression Orale sections; "C" is an everyday
  // conversation (no exam framing) — what a beginner actually needs first.
  section: "A" | "B" | "C";
  title: string;
  prompt: string;
  points: string[];
  // English gloss + clues, authored for the lower levels. Empty at b1/b2.
  prompt_en?: string;
  points_en?: string[];
};
// A word the examiner flagged from a conversation, offered for the review deck.
export type VocabCandidate = {
  card_key: string;
  fr: string;
  en: string;
  level: string;
};

// Multipart upload of recorded audio (FormData — don't set Content-Type by hand).
// `topicId` (optional) frames the examiner session around an authored topic.
export async function postSpeechTurn(
  audio: Blob,
  mode: string,
  topicId = "",
  sessionId = ""
): Promise<SpeechTurnResult> {
  const token = getToken();
  const form = new FormData();
  form.append("audio", audio, "turn.webm");
  form.append("mode", mode);
  if (topicId) form.append("topic_id", topicId);
  if (sessionId) form.append("session_id", sessionId);
  const res = await fetch(`${BASE}/speech/turn`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: form,
  });
  if (!res.ok) throw await errorFrom(res);
  return res.json();
}

export type SpeechOpenerResult = {
  turn_id?: number;
  over_budget: boolean;
  reply_text?: string;
  reply_audio_url?: string | null;
};

// The examiner's opening line for a fresh session (agent speaks first). Form POST,
// no audio — mirrors postSpeechTurn's multipart style.
export async function postSpeechOpener(
  mode: string,
  topicId = "",
  sessionId = ""
): Promise<SpeechOpenerResult> {
  const token = getToken();
  const form = new FormData();
  form.append("mode", mode);
  if (topicId) form.append("topic_id", topicId);
  if (sessionId) form.append("session_id", sessionId);
  const res = await fetch(`${BASE}/speech/opener`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: form,
  });
  if (!res.ok) throw await errorFrom(res);
  return res.json();
}

// --- shapes (subset of what the backend returns) ---
export type TokenResponse = { access_token: string; token_type: string };
export type Unit = {
  id: string;
  title: string;
  icon: string;
  lessons: string[];
  unlock: { type: string; requires: string[] };
  status: "locked" | "available" | "complete";
};
export type PathView = {
  level: string;
  units: Unit[];
  passed_lessons: string[];
  waived_lessons: string[];
  // Lesson id -> title, for packs whose ids aren't readable ("es-greetings-01"); empty for French.
  lesson_titles?: Record<string, string>;
};
export type Exercise = Record<string, any> & { id: string; type: string };
export type Lesson = {
  id: string;
  title: string;
  grammar_point?: string;
  pass_threshold?: number;
  new_vocab?: string[];
  exercises: Exercise[];
};
export type LessonResult = {
  lesson_id: string;
  passed: boolean;
  first_pass: boolean;
  streak: number;
  xp: number;
  // present on a failing result: attempt count + whether the escape hatch is offered
  attempts?: number;
  can_waive?: boolean;
  waived?: boolean;
};
// A review card's vocab metadata. Content cards carry an `audio` storage key; personal
// cards (from "My deck") carry `personal: true` and an `audio_url` (lazy-synthesized).
export type ReviewVocab = {
  fr: string;
  en: string;
  audio?: string;
  gender?: string;
  ipa?: string;
  personal?: boolean;
  audio_url?: string;
};
export type DueCard = {
  card_key: string;
  due: string;
  difficulty?: number | null; // FSRS 1–10, null until first review
  vocab: ReviewVocab | null;
};
// A card in the "hardest for you" deck (Slice 2), ranked by FSRS difficulty.
export type HardCard = { card_key: string; difficulty: number; due: string; vocab: ReviewVocab | null };

// A word lookup previewed before adding a personal card. Cached server-side, so a
// repeat lookup is instant; `audio_url` plays the pronunciation before adding.
export type PersonalEnrichment = {
  fr: string;
  en: string;
  pos: string;
  gender: string;
  ipa: string;
  gender_source: string;
  audio_url?: string | null;
};
export type WordForm = { label: string; fr: string };
export type WordExample = { fr: string; en: string };
export type PersonalCard = {
  card_key: string;
  fr: string;
  en: string;
  gender: string;
  pos: string;
  ipa: string;
  source: string;
  audio_url: string;
};
export type Me = { user_id: number; level: string; xp: number; streak: number; last_active: string | null; xp_today: number; daily_goal: number };
export type BoardMember = { user_id: number; display_name: string; level: string; xp: number; streak: number };
export type Drill = {
  lesson_id: string;
  over_budget: boolean;
  drill: string;
  provider: string;
  model: string;
  tokens_used_today: number;
  daily_budget: number;
};

export type CompSetSummary = {
  id: string;
  skill: "reading" | "listening";
  title: string;
  accent: string | null;
  time_limit_seconds: number | null;
  allow_replay: boolean;
  questions: number;
  exam: "tef" | "tcf";
  topic: string | null;
};
export type CompQuestion = { id: string; prompt: string; options: string[] };
export type CompSetView = {
  id: string;
  skill: "reading" | "listening";
  title: string;
  level: string;
  time_limit_seconds: number | null;
  allow_replay: boolean;
  accent: string | null;
  questions: CompQuestion[];
  passage?: string;
  audio_url?: string;
};
export type CompQResult = {
  question_id: string;
  correct: boolean;
  your_answer: string | null;
  correct_answer: string;
  explain: string;
};
export type CompResult = {
  set_id: string;
  score: number;
  correct: number;
  total: number;
  passed: boolean;
  first_pass: boolean;
  over_time: boolean;
  xp: number;
  streak: number;
  results: CompQResult[];
};

export type WritingTaskSummary = {
  id: string;
  section: "A" | "B";
  title: string;
  prompt: string;
  min_words: number;
  max_words: number | null;
  target_vocab_fr?: string[];
};
export type CriterionScore = { name: string; score: number; comment: string };
export type InlineCorrection = { excerpt: string; correction: string; explanation: string; reference: string };
export type WritingFeedback = {
  clb_estimate: number;
  criteria: CriterionScore[];
  corrections: InlineCorrection[];
  overall: string;
};
export type WritingGrade = {
  task_id: string;
  over_budget: boolean;
  word_count: number;
  meets_min_words?: boolean;
  submission_id?: number;
  provider?: string;
  model?: string;
  feedback: WritingFeedback | null;
};

export type ExamSection = {
  skill: "reading" | "listening" | "writing" | "speaking";
  time_limit_seconds: number;
  comprehension_set_ids?: string[];
  writing_task_ids?: string[];
  speaking_prompts?: string[];
};
// "tef": one cross-level TEF Canada exam scored in CLB bands; a diploma ("delf",
// "dele"): a per-level mock scored /25 per section, pass/fail by the diploma's rule.
export type DiplomaFormat = "delf" | "dele";
export type ExamFormat = "tef" | DiplomaFormat; // diploma copy: ./diplomas.ts
export type ExamBlueprint = {
  id: string;
  level: string;
  title: string;
  format?: ExamFormat;
  sections: ExamSection[];
};
export type ExamBlueprintSummary = { id: string; title: string; sections: number; format?: ExamFormat };
export type ClbReport = {
  format?: "tef";
  per_skill: Record<string, number>;
  overall: number | null;
  target_met: boolean;
  note: string;
};
export type DiplomaReport = {
  format: DiplomaFormat;
  per_skill: Record<string, number>;
  total: number;
  max: number;
  passed: boolean;
  note: string;
};
export type ExamReport = ClbReport | DiplomaReport;
export type ExamSectionResult = {
  skill: ExamSection["skill"];
  correct?: number;
  total?: number;
  clb_estimate?: number;
  score?: number; // diploma writing/speaking, points /25
};
export type ExamAttemptSummary = {
  attempt_id: number;
  blueprint_id: string;
  level: string;
  status: string;
  clb_report: ExamReport | null;
  started_at: string;
  finished_at: string | null;
};

export type WeakSpot = {
  id: number;
  set_id: string;
  set_title: string;
  skill: string;
  question_id: string;
  prompt: string;
  options: string[];
  explain: string;
  times_missed: number;
};
export type WeakSpotAnswer = {
  correct: boolean;
  correct_answer: string;
  explain: string;
  resolved: boolean;
};

export type SkillReadiness = { best: number; recent: number; trend: number[] };
export type Readiness = {
  attempts: number;
  per_skill: Record<string, SkillReadiness>;
  overall: number | null;
  target_met: boolean;
  weakest_skill: string | null;
  target_clb: number;
};

export type VocabCard = {
  id: string;
  fr: string;
  en: string;
  level?: string;
  audio?: string;
  pos?: string;
  tags?: string[];
  gender?: "" | "m" | "f" | "n" | "mf"; // "" = not gendered; "n" = neuter (German)
  fem?: string; // feminine spelling, present for gender "mf"
  fem_audio?: string; // feminine pronunciation key, present for gender "mf"
  ipa?: string; // checked IPA for `fr` (scripts/build_vocab_ipa.py)
  fem_ipa?: string; // checked IPA for `fem`
  known?: boolean;
  in_review?: boolean;
  verb_group?: "regular" | "irregular"; // verbs only
  conjugation?: [string, string][]; // verbs only: present tense, [subject, verb] rows
  tcf_decks?: { level: string; topic: string }[]; // TCF reading sets that picked this word
};

export type GrammarItem = {
  unit_id: string;
  unit_title: string;
  lesson_id: string;
  lesson_title: string;
  grammar_point: string;
  grammar_category: string; // grammatical family; "" if the lesson predates categories
};

// The server's language pack (GET /health); see language.tsx.
export type Language = {
  code: string;
  name: string; // English name, for UI copy: "French"
  locale: string; // BCP-47: "fr-CA"
  ui: { brand: string; brand_mark: string; lookup_example: string; type_here: string; translate_here: string; answer_here: string;
    exam: string; // "TEF" / "DELE"
    scale: string; // "CLB" / "Band"
    estimate: string; // "CLB estimate"
    goal_label: string; // fixed writing target ("" = none: show the result's CEFR level)
    topic_sets: string; // "TCF" / "Short-text": the short-document topic reading sets
  };
  has_lexicon?: boolean;
  lexicon_credit?: { what: string; name: string; url: string }; // its source beside Wiktionary
  typed_spellings?: Record<string, string>; // letters a typed answer may spell out: { ä: "ae" }
};

export const api = {
  health: () => req<{ language?: Language }>("/health"),
  signup: (b: { email: string; password: string; invite_code: string; display_name: string }) =>
    req<TokenResponse>("/auth/signup", { method: "POST", body: JSON.stringify(b) }),
  login: (b: { email: string; password: string }) =>
    req<TokenResponse>("/auth/login", { method: "POST", body: JSON.stringify(b) }),

  levels: () => req<{ levels: string[] }>("/content/levels"),
  path: (level = "a1") => req<PathView>(`/content/path?level=${encodeURIComponent(level)}`),
  grammar: (level = "a1") =>
    req<{ level: string; items: GrammarItem[] }>(
      `/content/grammar?level=${encodeURIComponent(level)}`,
    ),
  lesson: (id: string) => req<Lesson>(`/content/lessons/${encodeURIComponent(id)}`),
  // Omit `level` to fetch every level's vocab at once (each card carries its level).
  vocab: (level?: string, tag?: string) => {
    const q = new URLSearchParams();
    if (level) q.set("level", level);
    if (tag) q.set("tag", tag);
    const qs = q.toString();
    return req<{ cards: VocabCard[] }>(`/content/vocab${qs ? `?${qs}` : ""}`);
  },
  setKnown: (card_key: string, known: boolean) =>
    req<{ card_key: string; known: boolean }>("/content/vocab/known", {
      method: "POST",
      body: JSON.stringify({ card_key, known }),
    }),
  addToReview: (card_key: string) =>
    req<{ card_key: string; added: boolean }>("/srs/add", {
      method: "POST",
      body: JSON.stringify({ card_key }),
    }),
  submitResult: (id: string, score: number) =>
    req<LessonResult>(`/progress/lessons/${encodeURIComponent(id)}/result`, {
      method: "POST",
      body: JSON.stringify({ score }),
    }),
  waiveLesson: (id: string) =>
    req<LessonResult>(`/progress/lessons/${encodeURIComponent(id)}/waive`, { method: "POST" }),

  // Personal decks (Slice E): preview a word's dictionary entry, add it, list "My deck".
  personalPreview: (word: string) =>
    req<{
      enrichment: PersonalEnrichment | null;
      over_budget?: boolean;
      in_course?: string;
      also?: { fr: string; en: string }[];
    }>(
      "/vocab/personal/preview",
      { method: "POST", body: JSON.stringify({ word }) }
    ),
  personalAdd: (b: {
    fr: string;
    en: string;
    gender?: string;
    pos?: string;
    ipa?: string;
    source?: string;
  }) =>
    req<{ card: PersonalCard; added: boolean; review_seeded: boolean }>("/vocab/personal", {
      method: "POST",
      body: JSON.stringify(b),
    }),
  myDeck: () => req<{ cards: PersonalCard[] }>("/vocab/personal"),

  // Study extras for ANY vocab card (personal `uv:` key OR content vocab id):
  // - vocabExtra: stored forms + example history, no generation (hydrate on panel open)
  // - vocabForms: forms, generated once then cached per user
  // - vocabExamples: FRESH sentences each press, prepended to the rolling history
  vocabExtra: (card_key: string) =>
    req<{ forms: WordForm[] | null; examples: WordExample[] }>("/vocab/extra", {
      method: "POST",
      body: JSON.stringify({ card_key }),
    }),
  vocabForms: (card_key: string) =>
    req<{ forms: WordForm[]; cached?: boolean; over_budget?: boolean }>("/vocab/forms", {
      method: "POST",
      body: JSON.stringify({ card_key }),
    }),
  vocabExamples: (card_key: string) =>
    req<{ examples: WordExample[]; fresh?: WordExample[]; over_budget?: boolean }>(
      "/vocab/examples",
      { method: "POST", body: JSON.stringify({ card_key }) }
    ),

  queue: (limit = 20) => req<{ due: DueCard[] }>(`/srs/queue?limit=${limit}`),
  hardest: (limit = 30) => req<{ cards: HardCard[] }>(`/srs/hardest?limit=${limit}`),
  review: (card_key: string, rating: "again" | "hard" | "good" | "easy") =>
    req<{ card_key: string; due: string }>("/srs/review", {
      method: "POST",
      body: JSON.stringify({ card_key, rating }),
    }),

  me: () => req<Me>("/progress/me"),
  board: () => req<{ members: BoardMember[] }>("/progress/board"),

  drill: (lesson_id: string, attempt?: string) =>
    req<Drill>("/tutor/drill", { method: "POST", body: JSON.stringify({ lesson_id, attempt }) }),

  comprehensionSets: (level = "a1", skill?: "reading" | "listening") =>
    req<{ sets: CompSetSummary[] }>(
      `/comprehension/sets?level=${encodeURIComponent(level)}${skill ? `&skill=${skill}` : ""}`
    ),
  comprehensionSet: (id: string) => req<CompSetView>(`/comprehension/sets/${encodeURIComponent(id)}`),
  submitComprehension: (id: string, answers: Record<string, string>, elapsed_seconds: number) =>
    req<CompResult>(`/comprehension/sets/${encodeURIComponent(id)}/submit`, {
      method: "POST",
      body: JSON.stringify({ answers, elapsed_seconds }),
    }),

  writingTasks: (level = "a1", section?: "A" | "B") =>
    req<{ tasks: WritingTaskSummary[] }>(
      `/assessment/tasks?level=${encodeURIComponent(level)}${section ? `&section=${section}` : ""}`
    ),
  writingTask: (id: string) => req<WritingTaskSummary & { level: string }>(`/assessment/tasks/${encodeURIComponent(id)}`),
  submitWriting: (id: string, text: string) =>
    req<WritingGrade>(`/assessment/tasks/${encodeURIComponent(id)}/submit`, {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  speechHistory: () => req<{ turns: SpeechHistoryTurn[] }>("/speech/history"),
  // English subtitle for one examiner line, fetched when the learner asks for it.
  // Cached server-side on the turn, so toggling it again costs nothing.
  speechTranslate: (turnId: number) =>
    req<{ reply_en: string; cached?: boolean; over_budget?: boolean }>(
      `/speech/turn/${turnId}/translate`,
      { method: "POST" }
    ),
  speechStatus: () => req<{ available: boolean }>("/speech/status"),
  speakingTopics: (level: string, section?: "A" | "B") =>
    req<{ topics: SpeakingTopic[] }>(
      `/speech/topics?level=${encodeURIComponent(level)}${section ? `&section=${section}` : ""}`
    ),
  // End-of-conversation debrief: content-bank words to review + `new_words` (rich tier,
  // Slice 3c) the learner used that aren't in the bank yet — offered for their own deck.
  speechVocabReview: (sessionId: string) =>
    req<{ candidates: VocabCandidate[]; new_words?: string[]; over_budget?: boolean }>(
      `/speech/session/${encodeURIComponent(sessionId)}/vocab-review`,
      { method: "POST" }
    ),
  // One-click: enrich a spoken word (Slice D) and add it to the personal deck (Slice E).
  personalAddFromWord: (word: string, source = "speaking") =>
    req<{ card: PersonalCard | null; added: boolean; over_budget?: boolean }>(
      "/vocab/personal/from-word",
      { method: "POST", body: JSON.stringify({ word, source }) }
    ),
  // Most recent prior conversation, to resurface its review words on return.
  speechLastSession: (excludeId = "") =>
    req<{ session_id: string | null }>(
      `/speech/last-session${excludeId ? `?exclude=${encodeURIComponent(excludeId)}` : ""}`
    ),

  readiness: () => req<Readiness>("/exam/readiness"),
  weakSpots: () => req<{ weak_spots: WeakSpot[] }>("/progress/weak-spots"),
  answerWeakSpot: (id: number, chosen: string) =>
    req<WeakSpotAnswer>(`/progress/weak-spots/${id}/answer`, {
      method: "POST",
      body: JSON.stringify({ chosen }),
    }),
  dismissWeakSpot: (id: number) =>
    req<{ id: number; resolved: boolean }>(`/progress/weak-spots/${id}/dismiss`, {
      method: "POST",
    }),
  examBlueprints: (level = "a1") => req<{ blueprints: ExamBlueprintSummary[] }>(`/exam/blueprints?level=${encodeURIComponent(level)}`),
  examStart: (blueprint_id: string) =>
    req<{ attempt_id: number; blueprint: ExamBlueprint }>("/exam/start", {
      method: "POST",
      body: JSON.stringify({ blueprint_id }),
    }),
  examAttempt: (attemptId: number) =>
    req<{
      attempt_id: number;
      blueprint: ExamBlueprint;
      status: string;
      recorded: string[];
      remaining: string[];
      clb_report: ExamReport | null;
    }>(`/exam/attempts/${attemptId}`),
  examSection: (attemptId: number, body: ExamSectionResult) =>
    req<{ skill: string; clb: number | null; score: number | null; recorded: string[] }>(`/exam/${attemptId}/section`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  examFinish: (attemptId: number) =>
    req<{ attempt_id: number; report: ExamReport; xp: number; streak: number }>(
      `/exam/${attemptId}/finish`,
      { method: "POST" },
    ),
  examHistory: () => req<{ attempts: ExamAttemptSummary[] }>("/exam/history"),
};
