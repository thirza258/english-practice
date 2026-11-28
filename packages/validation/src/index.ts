import { z } from "zod";

export const onboardingSchema = z.object({
  cefr_level: z.enum(["A1", "A2", "B1", "B2", "C1", "C2"]),
  learning_goal: z.string().min(2, "Please enter your main learning goal"),
  daily_practice_target: z.number().min(5).max(120).default(20),
  preferred_difficulty: z.enum(["beginner", "intermediate", "advanced", "ielts_8_9", "all"]).default("intermediate"),
  priorities: z.array(z.string()).min(1, "Select at least one skill priority"),
  native_language: z.string().optional(),
  professional_field: z.string().optional(),
  topics_of_interest: z.array(z.string()).optional(),
  target_band: z.number().min(4.0).max(9.0).optional().default(7.5),
});

export type OnboardingFormValues = z.infer<typeof onboardingSchema>;

export const correctionSchema = z.object({
  original: z.string(),
  corrected: z.string(),
  moreNatural: z.string().optional(),
  explanation: z.string(),
  category: z.enum(["grammar", "vocabulary", "collocation", "register", "pronunciation", "relevance"]),
  severity: z.enum(["critical", "minor", "enhancement"]),
});

export const contrastivePairSchema = z.object({
  incorrect: z.string(),
  correct: z.string(),
  rule: z.string(),
});

export const englishEvaluationSchema = z.object({
  score: z.number().min(0).max(100),
  overallBand: z.number().min(1.0).max(9.0).optional(),
  grammar: z.number().min(0).max(100),
  vocabulary: z.number().min(0).max(100),
  fluency: z.number().min(0).max(100),
  naturalness: z.number().min(0).max(100),
  pronunciation: z.number().min(0).max(100).optional(),
  wordsPerMinute: z.number().optional(),
  fillerDensity: z.number().optional(),
  typeTokenRatio: z.number().optional(),
  corrections: z.array(correctionSchema),
  recommendations: z.array(z.string()),
  contrastivePairs: z.array(contrastivePairSchema).optional(),
});

export const submitLessonSchema = z.object({
  draft: z.string().max(10000),
  answers: z.record(z.string()),
  reviewed: z.boolean(),
  practised_aloud: z.boolean().optional(),
});

export const submitDailyChallengeSchema = z.object({
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Must be YYYY-MM-DD format"),
  answer: z.number().int().min(0),
});

export const syncActionSchema = z.object({
  id: z.string(),
  type: z.enum(["RECORD_SRS_REVIEW", "COMPLETE_DAILY_CHALLENGE", "SUBMIT_LESSON", "SUBMIT_VOCAB_EXAMPLE"]),
  payload: z.record(z.any()),
  createdAt: z.string(),
  retryCount: z.number().optional(),
});

export const offlineSyncSchema = z.object({
  device_id: z.string(),
  actions: z.array(syncActionSchema),
});
