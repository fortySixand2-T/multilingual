import type { DiplomaFormat, DiplomaReport, ExamReport } from "./api";

// Learner-facing copy for each per-level diploma mock (each section /25). The pass
// rules themselves are computed server-side (app/exam/clb.py); this only words them.
export const DIPLOMAS: Record<
  DiplomaFormat,
  { name: string; section: string; passTotal: string; rule: string; fail: string }
> = {
  delf: {
    name: "DELF",
    section: "épreuve",
    passTotal: "50/100",
    rule: "50/100 and at least 5/25 in every section",
    fail: "a pass needs 50/100 and at least 5/25 in every épreuve",
  },
  dele: {
    name: "DELE",
    section: "prueba",
    passTotal: "60/100",
    rule: "60/100: at least 30/50 in reading + writing and 30/50 in listening + speaking",
    fail: "a pass needs 30/50 in reading + writing and 30/50 in listening + speaking",
  },
};

export const DIPLOMA_FORMATS = Object.keys(DIPLOMAS) as DiplomaFormat[];

export const isDiploma = (format?: string): format is DiplomaFormat =>
  !!format && DIPLOMA_FORMATS.includes(format as DiplomaFormat);

export const isDiplomaReport = (report: ExamReport): report is DiplomaReport => isDiploma(report.format);

// Which diploma a blueprint id names ("delf-a1-1", "es-dele-a1-1"), for attempts
// listed before they carry a report.
export const diplomaOfId = (id: string): DiplomaFormat | undefined =>
  DIPLOMA_FORMATS.find((f) => new RegExp(`(^|-)${f}-`).test(id));
