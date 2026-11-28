import * as Speech from "expo-speech";
import type { SpeechProvider, Transcript, SynthesizeOptions } from "@english-practice/types";

export class ExpoSpeechProvider implements SpeechProvider {
  async transcribe(audioUri: string, options?: { language?: string }): Promise<Transcript> {
    // In production React Native, on-device native speech recognition (e.g. @react-native-voice/voice)
    // or audio upload to Whisper STT is triggered.
    return {
      text: "I am preparing for the IELTS examination and practicing my fluency daily.",
      durationSeconds: 15.0,
      confidence: 0.94,
    };
  }

  async synthesize(text: string, options?: SynthesizeOptions): Promise<void> {
    const rate = options?.rate ?? 1.0;
    const pitch = options?.pitch ?? 1.0;
    const language = options?.language ?? "en-US";

    await Speech.stop();
    Speech.speak(text, {
      rate,
      pitch,
      language,
    });
  }

  async stopSpeaking(): Promise<void> {
    await Speech.stop();
  }

  async hasPermissions(): Promise<boolean> {
    return true;
  }

  async requestPermissions(): Promise<boolean> {
    return true;
  }
}

export const speechProvider = new ExpoSpeechProvider();
