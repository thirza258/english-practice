export interface CourseSummary {
  slug: string;
  title: string;
  category: string;
  level: string;
  description: string;
  outcomes: string[];
  project: string;
  minutes: number;
  lesson_count: number;
  completed_count: number;
  percent: number;
  is_complete: boolean;
  is_ielts: boolean;
  skill: string;
  next_lesson_slug: string;
}

export interface Section {
  title: string;
  text: string;
}

export interface Example {
  before: string;
  after: string;
  explanation: string;
}

export interface MultipleChoiceQuestion {
  prompt: string;
  options: string[];
  correct: number;
  explanation: string;
}

export interface Assignment {
  prompt: string;
  min_words: number;
  checklist: string[];
  sample: string;
  label: string;
}

export interface Activity {
  kind: string;
  title: string;
  text: string;
  seconds: number;
  preparation_seconds: number;
  map_rows: string[][];
}

export interface LessonDetail {
  slug: string;
  title: string;
  minutes: number;
  goal: string;
  skill: string;
  level: string;
  technique: string;
  sections: Section[];
  example: Example;
  questions: MultipleChoiceQuestion[];
  assignment: Assignment;
  activity: Activity | null;
}

export interface DailyChallengeQuestion {
  prompt: string;
  options: string[];
}

export interface DailyChallenge {
  word: string;
  word_class: string;
  meaning: string;
  example: string;
  question: DailyChallengeQuestion;
}

export interface ListeningExercise {
  id: string;
  title: string;
  course_slug: string;
  level: string;
  audio_text: string;
  activity_title: string;
  speeds: number[];
  modes: Array<"comprehension" | "dictation" | "shadowing">;
  questions: MultipleChoiceQuestion[];
  assignment: {
    prompt: string;
    min_words: number;
    sample: string;
  };
}
