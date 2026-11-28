import { SRSRating } from "./vocabulary.js";

export type SyncActionType =
  | "RECORD_SRS_REVIEW"
  | "COMPLETE_DAILY_CHALLENGE"
  | "SUBMIT_LESSON"
  | "SUBMIT_VOCAB_EXAMPLE";

export interface RecordSRSReviewPayload {
  skill: string;
  rating: SRSRating;
  timestamp?: string;
}

export interface CompleteDailyChallengePayload {
  date: string;
  answer: number;
}

export interface SubmitLessonPayload {
  course_slug: string;
  lesson_slug: string;
  draft: string;
  answers: Record<string, string>;
  reviewed?: boolean;
}

export interface SubmitVocabExamplePayload {
  word: string;
  sentence: string;
}

export interface SyncAction {
  id: string;
  type: SyncActionType;
  payload: Record<string, any>;
  createdAt: string;
  retryCount?: number;
}

export interface BatchSyncRequest {
  device_id: string;
  actions: SyncAction[];
}

export interface BatchSyncResponse {
  ok: boolean;
  processed_count: number;
  profile: any;
  learning: any;
}
