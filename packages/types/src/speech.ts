export interface TranscriptSegment {
  text: string;
  confidence: number;
  startTime: number;
  endTime: number;
}

export interface Transcript {
  text: string;
  durationSeconds: number;
  confidence: number;
  segments?: TranscriptSegment[];
}

export interface SynthesizeOptions {
  rate?: number; // 0.75, 1.0, 1.25, 1.5
  pitch?: number;
  language?: string; // e.g. "en-US", "en-GB"
}

export interface SpeechProvider {
  /** Transcribe audio or speech input into text */
  transcribe(audioUri: string, options?: { language?: string }): Promise<Transcript>;

  /** Synthesize text into audible device speech */
  synthesize(text: string, options?: SynthesizeOptions): Promise<void>;

  /** Stop speaking synthesis immediately */
  stopSpeaking(): Promise<void>;

  /** Check if device microphone permissions are granted */
  hasPermissions(): Promise<boolean>;

  /** Request microphone permissions */
  requestPermissions(): Promise<boolean>;
}
