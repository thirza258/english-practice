export type CEFRLevel = "A1" | "A2" | "B1" | "B2" | "C1" | "C2";

export interface BandScores {
  Listening: number;
  Reading: number;
  Writing: number;
  Speaking: number;
  Grammar: number;
}

export type MasteryBreakdown = Record<string, number>;

export interface LearnerProfileReport {
  cefr_level: CEFRLevel;
  ielts_estimate: string;
  ielts_overall: number;
  bands: BandScores;
  strong_skills: string[];
  weak_skills: string[];
  critical_weakness: string;
  recommended_next: string;
  mastery_breakdown: MasteryBreakdown;
  recent_errors?: Array<{
    skill: string;
    subcategory?: string;
    severity?: string;
    timestamp?: string;
  }>;
}

export interface Badge {
  name: string;
  description: string;
  earned: boolean;
}

export interface WeekDayActivity {
  date: string;
  active: boolean;
  today: boolean;
}

export interface LearningRewardsSummary {
  xp: number;
  level: number;
  level_progress: number;
  level_max: number;
  xp_to_next_level: number;
  streak: number;
  best_streak: number;
  active_today: boolean;
  completed_lessons: number;
  completed_courses: number;
  daily_count: number;
  badges: Badge[];
  week: WeekDayActivity[];
}

export interface WeeklyStudyPlanDay {
  day: string;
  module: string;
  duration: string;
  activity: string;
}

export interface StudyPlan {
  current_band: number;
  target_band: number;
  weeks_to_exam: number;
  weekly_schedule: WeeklyStudyPlanDay[];
  milestones: Array<{ week: number; goal: string }>;
}
