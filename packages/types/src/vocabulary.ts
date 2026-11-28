export interface CommonMistake {
  incorrect: string;
  correct: string;
  reason: string;
}

export interface VocabularyCard {
  word: string;
  part_of_speech: string;
  cefr: string;
  ielts_topic: string;
  definition: string;
  collocations: string[];
  common_mistakes: CommonMistake[];
  example_sentence: string;
  synonyms?: string[];
}

export type SRSRating = "again" | "hard" | "good" | "easy" | 1 | 2 | 3 | 4;

export interface VocabularySRSState {
  word: string;
  interval_days: number;
  repetitions: number;
  lapses: number;
  ease_factor: number;
  due_date: string;
  last_reviewed: string;
  rating?: string;
  mastery_percent?: number;
}

export interface VocabularySentenceEvaluation {
  valid: boolean;
  score: number;
  feedback: string;
  collocation_used: string | null;
  common_mistake?: CommonMistake;
}
