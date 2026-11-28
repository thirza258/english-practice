export type EvaluationCategory = "grammar" | "vocabulary" | "collocation" | "register" | "pronunciation" | "relevance";
export type EvaluationSeverity = "critical" | "minor" | "enhancement";

export interface Correction {
  original: string;
  corrected: string;
  moreNatural?: string;
  explanation: string;
  category: EvaluationCategory;
  severity: EvaluationSeverity;
}

export interface ContrastivePair {
  incorrect: string;
  correct: string;
  rule: string;
}

export interface EnglishEvaluation {
  score: number;
  overallBand?: number;
  grammar: number;
  vocabulary: number;
  fluency: number;
  naturalness: number;
  pronunciation?: number;
  wordsPerMinute?: number;
  fillerDensity?: number;
  typeTokenRatio?: number;
  corrections: Correction[];
  recommendations: string[];
  contrastivePairs?: ContrastivePair[];
}

export interface SpeakingAnalysisResponse {
  ok: boolean;
  analysis: {
    overall_band: number;
    bands: {
      fluency: number;
      lexical_resource: number;
      grammatical_range: number;
      pronunciation: number;
    };
    words_per_minute: number;
    filler_count: number;
    filler_density: number;
    type_token_ratio: number;
    strengths: string[];
    issues: string[];
  };
}
