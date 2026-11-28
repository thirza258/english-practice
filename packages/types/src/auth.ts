import { LearnerProfileReport, LearningRewardsSummary } from "./learner.js";

export interface OnboardingData {
  cefr_level?: string;
  learning_goal?: string;
  daily_practice_target?: number;
  preferred_difficulty?: string;
  priorities?: string[];
  native_language?: string;
  professional_field?: string;
  topics_of_interest?: string[];
  target_band?: number;
}

export interface MobileSessionResponse {
  ok: boolean;
  access_token: string;
  refresh_token: string;
  session_key: string;
  profile: LearnerProfileReport;
  learning: LearningRewardsSummary;
}

export interface TokenRefreshResponse {
  ok: boolean;
  access_token: string;
  refresh_token: string;
}
