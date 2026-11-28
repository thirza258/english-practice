import { requestJson } from "./client.js";
import type {
  MobileSessionResponse,
  TokenRefreshResponse,
  OnboardingData,
  LearnerProfileReport,
  LearningRewardsSummary,
  CourseSummary,
  LessonDetail,
  DailyChallenge,
  ListeningExercise,
  VocabularyCard,
  VocabularySentenceEvaluation,
  SpeakingAnalysisResponse,
  StudyPlan,
  BatchSyncResponse,
  SyncAction,
} from "@english-practice/types";

export * from "./client.js";

// Auth
export async function createMobileSession(data: {
  device_id?: string;
  user_id?: string;
  onboarding_data?: OnboardingData;
}): Promise<MobileSessionResponse> {
  return requestJson<MobileSessionResponse>("/api/v1/auth/mobile-session/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function refreshSessionToken(
  refreshToken: string
): Promise<TokenRefreshResponse> {
  return requestJson<TokenRefreshResponse>("/api/v1/auth/token-refresh/", {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
}

// Learner & Profile
export async function getLearnerProfile(): Promise<{ ok: boolean; profile: LearnerProfileReport }> {
  return requestJson<{ ok: boolean; profile: LearnerProfileReport }>("/api/v1/learner/profile/");
}

export async function getDueSkillReviews(): Promise<{ ok: boolean; due_count: number; due_skills: string[] }> {
  return requestJson<{ ok: boolean; due_count: number; due_skills: string[] }>("/api/v1/learner/reviews/");
}

export async function recordSkillReview(skill: string, rating: string): Promise<any> {
  return requestJson("/api/v1/learner/record-review/", {
    method: "POST",
    body: JSON.stringify({ skill, rating }),
  });
}

export async function getLearningPlan(targetBand?: number, days?: number): Promise<{ ok: boolean; plan: StudyPlan }> {
  const params = new URLSearchParams();
  if (targetBand) params.set("target_band", targetBand.toString());
  if (days) params.set("days", days.toString());
  const query = params.toString() ? `?${params.toString()}` : "";
  return requestJson<{ ok: boolean; plan: StudyPlan }>(`/api/v1/learning-plan/${query}`);
}

// Courses & Lessons
export async function getCoursesList(): Promise<{ ok: boolean; courses: CourseSummary[]; learning: LearningRewardsSummary }> {
  return requestJson<{ ok: boolean; courses: CourseSummary[]; learning: LearningRewardsSummary }>("/api/v1/courses/");
}

export async function getCourseLessonDetail(
  courseSlug: string,
  lessonSlug: string
): Promise<{
  ok: boolean;
  course_slug: string;
  course_title: string;
  lesson_number: number;
  total_lessons: number;
  lesson: LessonDetail;
  saved_draft: string;
  completed: boolean;
  previous_lesson: { slug: string; title: string } | null;
  next_lesson: { slug: string; title: string } | null;
}> {
  return requestJson(`/api/v1/courses/${courseSlug}/${lessonSlug}/`);
}

export async function submitCourseLesson(
  courseSlug: string,
  lessonSlug: string,
  payload: {
    draft: string;
    answers: Record<string, string>;
    reviewed: boolean;
    practised_aloud?: boolean;
  }
): Promise<{
  ok: boolean;
  completed: boolean;
  newly_completed: boolean;
  all_questions_correct: boolean;
  correct_count: number;
  total_questions: number;
  word_count: number;
  min_words_required: number;
  min_words_met: boolean;
  xp_earned: number;
  question_evaluations: any[];
  learning: LearningRewardsSummary;
}> {
  return requestJson(`/api/v1/courses/${courseSlug}/${lessonSlug}/submit/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Daily Challenge
export async function getDailyChallenge(): Promise<{
  ok: boolean;
  date: string;
  already_solved: boolean;
  challenge: DailyChallenge;
  learning: LearningRewardsSummary;
}> {
  return requestJson("/api/v1/daily-challenge/");
}

export async function submitDailyChallenge(payload: {
  date: string;
  answer: number;
}): Promise<{
  ok: boolean;
  correct: boolean;
  correct_answer: number;
  explanation: string;
  xp_earned: number;
  learning: LearningRewardsSummary;
}> {
  return requestJson("/api/v1/daily-challenge/submit/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Speaking Practice
export async function evaluateSpeakingAttempt(payload: {
  transcript: string;
  duration_seconds?: number;
  part?: number;
  prompt_title?: string;
}): Promise<SpeakingAnalysisResponse> {
  return requestJson<SpeakingAnalysisResponse>("/api/v1/speaking/evaluate/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Vocabulary & SRS
export async function getVocabularyCards(topic?: string, limit: number = 10): Promise<{ ok: boolean; cards: VocabularyCard[] }> {
  const query = topic ? `?topic=${encodeURIComponent(topic)}&limit=${limit}` : `?limit=${limit}`;
  return requestJson<{ ok: boolean; cards: VocabularyCard[] }>(`/api/v1/vocabulary/cards/${query}`);
}

export async function submitVocabularySentence(
  word: string,
  sentence: string
): Promise<{ ok: boolean; evaluation: VocabularySentenceEvaluation }> {
  return requestJson<{ ok: boolean; evaluation: VocabularySentenceEvaluation }>("/api/v1/vocabulary/submit-example/", {
    method: "POST",
    body: JSON.stringify({ word, sentence }),
  });
}

// Listening Exercises
export async function getListeningExercises(): Promise<{ ok: boolean; exercises: ListeningExercise[] }> {
  return requestJson<{ ok: boolean; exercises: ListeningExercise[] }>("/api/v1/listening/exercises/");
}

// AI Tutor Chat
export async function sendTutorChatMessage(
  message: string,
  history: Array<{ role: string; content: string }> = []
): Promise<{ ok: boolean; reply: string; model?: string; status: string }> {
  return requestJson("/api/v1/tutor/chat/", {
    method: "POST",
    body: JSON.stringify({ message, history }),
  });
}

// Offline Batch Sync
export async function syncOfflineActions(
  deviceId: string,
  actions: SyncAction[]
): Promise<BatchSyncResponse> {
  return requestJson<BatchSyncResponse>("/api/v1/sync/", {
    method: "POST",
    body: JSON.stringify({ device_id: deviceId, actions }),
  });
}
