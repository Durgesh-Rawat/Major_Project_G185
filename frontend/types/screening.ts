export interface ScreeningResult {
  applicationId: string;
  candidateId: string;
  candidateName: string;
  jobId: string;
  /** All scores are 0–100 and are produced by the AI engine, never by the frontend. */
  overallScore: number;
  /** null = the engine could not assess this component (missing information); it is excluded from the overall score, not treated as 0. */
  skillsScore: number | null;
  experienceScore: number | null;
  educationScore: number | null;
  semanticScore: number | null;
  preferredSkillsMatched?: string[];
  /** Notes about unreliable extraction or fallbacks (e.g. keyword similarity used because the embedding model was unavailable). */
  extractionWarnings?: string[];
  embeddingBackend?: string | null;
  matchingSkills: string[];
  missingSkills: string[];
  strengths: string[];
  verificationAreas: string[];
  summary?: string | null;
  generatedAt: string;
  /** True only for mock/demo data — the UI shows a "Demo data" label when set. */
  isDemo?: boolean;
}

export interface ScreeningFilters {
  minScore?: number;
  maxScore?: number;
  sort?: "score_desc" | "score_asc" | "name";
}

export interface AnalyzeResponse {
  jobId: string;
  status: "QUEUED" | "RUNNING" | "COMPLETED" | "FAILED";
  runId?: string | null;
  analyzed?: number | null;
  total?: number | null;
  processed?: number | null;
  failed?: number | null;
  message?: string | null;
}
