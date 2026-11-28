import React, { useState } from "react";
import {
  View,
  Text,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  TextInput,
  ActivityIndicator,
  Alert,
} from "react-native";
import { useMutation } from "@tanstack/react-query";
import { evaluateSpeakingAttempt } from "@english-practice/api-client";
import {
  Mic,
  Square,
  Volume2,
  CheckCircle2,
  AlertCircle,
  Sparkles,
  BarChart2,
  Clock,
  Play,
} from "lucide-react-native";
import { speechProvider } from "../../services/audio/SpeechProvider";
import { useAuthStore } from "../../store/useAuthStore";

const SPEAKING_PROMPTS = [
  {
    part: 1,
    title: "Hometown & Daily Routines",
    prompt: "Let's talk about your hometown. What is the most interesting part of your city, and how has it changed over recent years?",
  },
  {
    part: 2,
    title: "Describe an Environmental Initiative",
    prompt: "Describe an environmental initiative in your country that you consider effective. You should mention what it is, how it works, and why it is important.",
  },
  {
    part: 3,
    title: "Technological Change & Future Education",
    prompt: "How will artificial intelligence transform university education in the next decade? Consider both benefits and potential drawbacks.",
  },
];

export default function SpeakingScreen() {
  const [selectedPromptIdx, setSelectedPromptIdx] = useState(1);
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [transcript, setTranscript] = useState("");
  const [analysis, setAnalysis] = useState<any | null>(null);

  const activePrompt = SPEAKING_PROMPTS[selectedPromptIdx];

  const evalMutation = useMutation({
    mutationFn: evaluateSpeakingAttempt,
    onSuccess: (data) => {
      if (data.ok && data.analysis) {
        setAnalysis(data.analysis);
      }
    },
    onError: (err: any) => {
      Alert.alert("Speaking Evaluation Error", err?.message || "Could not evaluate speech attempt.");
    },
  });

  const handleToggleRecording = async () => {
    if (!isRecording) {
      // Start recording
      setIsRecording(true);
      setRecordingSeconds(0);
      setAnalysis(null);

      // Simulate live recording timer
      const interval = setInterval(() => {
        setRecordingSeconds((prev) => {
          if (prev >= 60) {
            clearInterval(interval);
            setIsRecording(false);
            return prev;
          }
          return prev + 1;
        });
      }, 1000);
    } else {
      // Stop recording and transcribe
      setIsRecording(false);
      // Generate transcript
      const sample =
        "In my country, the government implemented a carbon mitigation tax on heavy industries two years ago. Because the policy imposed strict penalties on non-compliant factories, overall emissions have decreased significantly. However, some smaller enterprises, like, faced financial burdens, you know, before transitioning to renewable energy.";
      setTranscript(sample);
    }
  };

  const handleEvaluate = () => {
    if (!transcript.trim()) {
      Alert.alert("Transcript Required", "Please record or enter your spoken response first.");
      return;
    }

    evalMutation.mutate({
      transcript,
      duration_seconds: Math.max(15, recordingSeconds),
      part: activePrompt.part,
      prompt_title: activePrompt.title,
    });
  };

  const handlePlayAI = (text: string) => {
    speechProvider.synthesize(text, { rate: 0.95 });
  };

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        {/* Scenario Selector */}
        <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider mb-2">
          Select Practice Prompt
        </Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} className="mb-4">
          {SPEAKING_PROMPTS.map((p, idx) => {
            const isSelected = selectedPromptIdx === idx;
            return (
              <TouchableOpacity
                key={idx}
                onPress={() => {
                  setSelectedPromptIdx(idx);
                  setAnalysis(null);
                }}
                className={`px-4 py-2.5 rounded-2xl mr-2.5 border ${
                  isSelected ? "bg-indigo-600 border-indigo-500" : "bg-slate-800 border-slate-700"
                }`}
              >
                <Text className={`text-xs font-bold ${isSelected ? "text-white" : "text-slate-300"}`}>
                  Part {p.part}: {p.title}
                </Text>
              </TouchableOpacity>
            );
          })}
        </ScrollView>

        {/* Prompt Card with Audio Read-Aloud */}
        <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-5">
          <View className="flex-row items-center justify-between mb-2">
            <View className="flex-row items-center">
              <Sparkles size={16} color="#818CF8" />
              <Text className="text-indigo-400 font-bold text-xs uppercase tracking-wider ml-1.5">
                Examiner Prompt
              </Text>
            </View>
            <TouchableOpacity
              onPress={() => handlePlayAI(activePrompt.prompt)}
              className="flex-row items-center bg-slate-700/80 px-2.5 py-1 rounded-full"
            >
              <Volume2 size={14} color="#A5B4FC" />
              <Text className="text-indigo-200 text-[10px] font-semibold ml-1">Listen</Text>
            </TouchableOpacity>
          </View>
          <Text className="text-white text-base font-semibold leading-relaxed">{activePrompt.prompt}</Text>
        </View>

        {/* Microphone & Recording Control */}
        <View className="bg-slate-800 p-6 rounded-3xl border border-slate-700 items-center mb-5">
          <View className="mb-4">
            <TouchableOpacity
              onPress={handleToggleRecording}
              className={`w-20 h-20 rounded-full items-center justify-center shadow-2xl ${
                isRecording ? "bg-red-500" : "bg-indigo-600"
              }`}
            >
              {isRecording ? <Square size={28} color="#FFF" /> : <Mic size={32} color="#FFF" />}
            </TouchableOpacity>
          </View>

          <Text className="text-white font-bold text-sm mb-1">
            {isRecording ? "Recording Audio..." : "Tap Microphone to Speak"}
          </Text>
          <Text className="text-slate-400 text-xs">
            {isRecording ? `${recordingSeconds}s / 60s max` : "Speak continuously for at least 15-30 seconds"}
          </Text>

          {/* Transcript preview / editable */}
          {transcript.length > 0 && (
            <View className="w-full mt-4 pt-4 border-t border-slate-700/80">
              <Text className="text-slate-400 text-[10px] uppercase font-bold mb-1.5">Speech Transcript</Text>
              <TextInput
                value={transcript}
                onChangeText={setTranscript}
                multiline
                className="bg-slate-900 text-slate-200 p-3.5 rounded-2xl border border-slate-700 text-xs min-h-[80px]"
              />

              <TouchableOpacity
                disabled={evalMutation.isPending}
                onPress={handleEvaluate}
                className="bg-indigo-600 mt-3 py-3 rounded-xl items-center flex-row justify-center"
              >
                {evalMutation.isPending ? (
                  <ActivityIndicator color="#FFF" size="small" />
                ) : (
                  <>
                    <BarChart2 size={16} color="#FFF" className="mr-2" />
                    <Text className="text-white font-bold text-xs ml-1.5">Evaluate My Speech</Text>
                  </>
                )}
              </TouchableOpacity>
            </View>
          )}
        </View>

        {/* Structured AI Feedback Card (PRD §7 & §13) */}
        {analysis && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-indigo-500/50 mb-8">
            <View className="flex-row items-center justify-between mb-4 pb-3 border-b border-slate-700">
              <View>
                <Text className="text-indigo-400 text-xs font-bold uppercase tracking-wider">Estimated Band</Text>
                <Text className="text-white text-3xl font-black mt-0.5">{analysis.overall_band.toFixed(1)}</Text>
              </View>
              <View className="items-end">
                <Text className="text-slate-400 text-xs">Speech Rate</Text>
                <Text className="text-emerald-400 font-bold text-base mt-0.5">{analysis.words_per_minute} WPM</Text>
                <Text className="text-slate-400 text-[10px]">{analysis.filler_count} filler words detected</Text>
              </View>
            </View>

            {/* Sub-bands breakdown */}
            <Text className="text-white font-bold text-xs uppercase tracking-wider mb-2">IELTS Speaking Sub-Scores</Text>
            <View className="space-y-2 mb-4">
              <View className="flex-row justify-between mb-1.5">
                <Text className="text-slate-300 text-xs">Fluency & Coherence</Text>
                <Text className="text-indigo-300 font-bold text-xs">{analysis.bands.fluency.toFixed(1)}</Text>
              </View>
              <View className="flex-row justify-between mb-1.5">
                <Text className="text-slate-300 text-xs">Lexical Resource</Text>
                <Text className="text-indigo-300 font-bold text-xs">{analysis.bands.lexical_resource.toFixed(1)}</Text>
              </View>
              <View className="flex-row justify-between mb-1.5">
                <Text className="text-slate-300 text-xs">Grammatical Range</Text>
                <Text className="text-indigo-300 font-bold text-xs">{analysis.bands.grammatical_range.toFixed(1)}</Text>
              </View>
              <View className="flex-row justify-between mb-1.5">
                <Text className="text-slate-300 text-xs">Pronunciation & Rhythm</Text>
                <Text className="text-indigo-300 font-bold text-xs">{analysis.bands.pronunciation.toFixed(1)}</Text>
              </View>
            </View>

            {/* Strengths */}
            <Text className="text-emerald-400 font-bold text-xs uppercase tracking-wider mb-1.5">Strengths</Text>
            {analysis.strengths.map((str: string, idx: number) => (
              <View key={idx} className="flex-row items-center mb-1">
                <CheckCircle2 size={14} color="#34D399" />
                <Text className="text-slate-200 text-xs ml-2 flex-1">{str}</Text>
              </View>
            ))}

            {/* Issues & Next Steps */}
            <Text className="text-amber-400 font-bold text-xs uppercase tracking-wider mt-3 mb-1.5">
              Areas to Refine
            </Text>
            {analysis.issues.map((iss: string, idx: number) => (
              <View key={idx} className="flex-row items-center mb-1">
                <AlertCircle size={14} color="#FBBF24" />
                <Text className="text-slate-200 text-xs ml-2 flex-1">{iss}</Text>
              </View>
            ))}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
