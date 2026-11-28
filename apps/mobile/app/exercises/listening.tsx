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
import { useQuery } from "@tanstack/react-query";
import { getListeningExercises } from "@english-practice/api-client";
import {
  Headphones,
  Play,
  Square,
  Volume2,
  CheckCircle2,
  HelpCircle,
  RotateCcw,
  Sparkles,
} from "lucide-react-native";
import { speechProvider } from "../../services/audio/SpeechProvider";

export default function ListeningScreen() {
  const [selectedSpeed, setSelectedSpeed] = useState(1.0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [mode, setMode] = useState<"comprehension" | "dictation" | "shadowing">("comprehension");
  const [dictationInput, setDictationInput] = useState("");
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, number>>({});
  const [showResults, setShowResults] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["listening-exercises"],
    queryFn: getListeningExercises,
  });

  const exercises = data?.exercises || [];
  const [currentIdx, setCurrentIdx] = useState(0);
  const currentEx = exercises[currentIdx];

  const handlePlayAudio = async () => {
    if (!currentEx) return;
    if (isPlaying) {
      await speechProvider.stopSpeaking();
      setIsPlaying(false);
    } else {
      setIsPlaying(true);
      await speechProvider.synthesize(currentEx.audio_text, { rate: selectedSpeed });
      setIsPlaying(false);
    }
  };

  const handleSelectOption = (qIdx: number, optIdx: number) => {
    setSelectedAnswers({
      ...selectedAnswers,
      [qIdx]: optIdx,
    });
  };

  if (isLoading) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center">
        <ActivityIndicator size="large" color="#6366F1" />
        <Text className="text-slate-400 text-xs mt-3">Loading IELTS listening drills...</Text>
      </View>
    );
  }

  if (!currentEx) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center p-6">
        <Headphones size={48} color="#6366F1" className="mb-4" />
        <Text className="text-white font-bold text-lg text-center">No Exercises Found</Text>
      </View>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View className="flex-row items-center justify-between mb-4">
          <View>
            <Text className="text-indigo-400 text-[10px] font-bold uppercase tracking-wider">
              {currentEx.level} Listening Drill
            </Text>
            <Text className="text-white text-lg font-bold">{currentEx.title}</Text>
          </View>
          <Text className="text-slate-400 text-xs font-semibold">
            {currentIdx + 1} / {exercises.length}
          </Text>
        </View>

        {/* Speed Training Selector (PRD §9) */}
        <View className="bg-slate-800 p-4 rounded-3xl border border-slate-700 mb-4">
          <View className="flex-row items-center justify-between mb-2">
            <Text className="text-slate-300 text-xs font-semibold">Speed Training</Text>
            <Text className="text-indigo-400 font-bold text-xs">{selectedSpeed}x</Text>
          </View>

          <View className="flex-row justify-between">
            {[0.75, 1.0, 1.25, 1.5].map((s) => {
              const isSelected = selectedSpeed === s;
              return (
                <TouchableOpacity
                  key={s}
                  onPress={() => setSelectedSpeed(s)}
                  className={`w-[23%] py-2 rounded-xl border items-center ${
                    isSelected ? "bg-indigo-600 border-indigo-500" : "bg-slate-900 border-slate-700"
                  }`}
                >
                  <Text className={`text-xs font-bold ${isSelected ? "text-white" : "text-slate-400"}`}>
                    {s}x
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>

          {/* Audio Player Button */}
          <TouchableOpacity
            onPress={handlePlayAudio}
            className="bg-indigo-600 mt-4 py-3 rounded-2xl flex-row items-center justify-center shadow-lg"
          >
            {isPlaying ? (
              <>
                <Square size={18} color="#FFF" />
                <Text className="text-white font-bold text-sm ml-2">Stop Audio Playback</Text>
              </>
            ) : (
              <>
                <Play size={18} color="#FFF" />
                <Text className="text-white font-bold text-sm ml-2">Play Audio Passage ({selectedSpeed}x)</Text>
              </>
            )}
          </TouchableOpacity>
        </View>

        {/* Mode Selector */}
        <View className="flex-row justify-between mb-5">
          {(["comprehension", "dictation", "shadowing"] as const).map((m) => {
            const isSelected = mode === m;
            return (
              <TouchableOpacity
                key={m}
                onPress={() => setMode(m)}
                className={`w-[31%] py-2.5 rounded-xl border items-center ${
                  isSelected ? "bg-indigo-950/70 border-indigo-500" : "bg-slate-800 border-slate-700"
                }`}
              >
                <Text
                  className={`text-xs capitalize font-bold ${
                    isSelected ? "text-indigo-300" : "text-slate-400"
                  }`}
                >
                  {m}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>

        {/* Mode 1: Comprehension */}
        {mode === "comprehension" && (
          <View className="mb-6">
            <Text className="text-white font-bold text-sm mb-3">Answer Questions While Listening</Text>

            {currentEx.questions.map((q, qIdx) => (
              <View key={qIdx} className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-4">
                <Text className="text-slate-200 text-xs font-semibold mb-3">{q.prompt}</Text>

                {q.options.map((opt, optIdx) => {
                  const isSelected = selectedAnswers[qIdx] === optIdx;
                  const isCorrect = showResults && optIdx === q.correct;
                  const isWrong = showResults && isSelected && optIdx !== q.correct;

                  return (
                    <TouchableOpacity
                      key={optIdx}
                      disabled={showResults}
                      onPress={() => handleSelectOption(qIdx, optIdx)}
                      className={`p-3 rounded-xl border mb-2 flex-row items-center justify-between ${
                        isCorrect
                          ? "bg-emerald-950/80 border-emerald-500"
                          : isWrong
                          ? "bg-rose-950/80 border-rose-500"
                          : isSelected
                          ? "bg-indigo-950/70 border-indigo-500"
                          : "bg-slate-900/60 border-slate-700/60"
                      }`}
                    >
                      <Text
                        className={`text-xs flex-1 ${
                          isSelected ? "text-white font-bold" : "text-slate-300"
                        }`}
                      >
                        {opt}
                      </Text>
                      {isCorrect && <CheckCircle2 size={16} color="#34D399" />}
                    </TouchableOpacity>
                  );
                })}

                {showResults && (
                  <View className="bg-slate-900/90 p-2.5 rounded-xl border border-slate-700 mt-1">
                    <Text className="text-slate-300 text-[10px]">{q.explanation}</Text>
                  </View>
                )}
              </View>
            ))}

            <TouchableOpacity
              onPress={() => setShowResults(!showResults)}
              className="bg-indigo-600 py-3 rounded-xl items-center mb-8"
            >
              <Text className="text-white font-bold text-xs">
                {showResults ? "Hide Answers" : "Check Comprehension Answers"}
              </Text>
            </TouchableOpacity>
          </View>
        )}

        {/* Mode 2: Dictation */}
        {mode === "dictation" && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-8">
            <Text className="text-white font-bold text-sm mb-1">Dictation Drill</Text>
            <Text className="text-slate-400 text-xs mb-3">
              Listen carefully to the audio and transcribe what you hear word-for-word.
            </Text>

            <TextInput
              value={dictationInput}
              onChangeText={setDictationInput}
              placeholder="Type your transcript here..."
              placeholderTextColor="#64748B"
              multiline
              className="bg-slate-900 text-white p-3.5 rounded-2xl border border-slate-700 text-xs min-h-[100px] mb-3"
            />

            <TouchableOpacity
              onPress={() => setShowResults(true)}
              className="bg-indigo-600 py-2.5 rounded-xl items-center mb-3"
            >
              <Text className="text-white font-bold text-xs">Compare with Original Script</Text>
            </TouchableOpacity>

            {showResults && (
              <View className="bg-slate-900/90 p-3.5 rounded-2xl border border-slate-700">
                <Text className="text-indigo-400 font-bold text-xs mb-1">Authentic Transcript:</Text>
                <Text className="text-slate-200 text-xs leading-relaxed italic">
                  "{currentEx.audio_text}"
                </Text>
              </View>
            )}
          </View>
        )}

        {/* Mode 3: Shadowing */}
        {mode === "shadowing" && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-8">
            <View className="flex-row items-center mb-2">
              <Sparkles size={16} color="#818CF8" />
              <Text className="text-indigo-400 font-bold text-xs uppercase tracking-wider ml-1.5">
                Shadowing Technique
              </Text>
            </View>
            <Text className="text-slate-300 text-xs leading-relaxed mb-4">
              Listen to the speaker and repeat immediately with a fraction of a second delay. Mimic the speaker's intonation, linking sounds, and rhythm.
            </Text>

            <View className="bg-slate-900/90 p-4 rounded-2xl border border-slate-700 mb-4">
              <Text className="text-slate-400 text-[10px] font-bold uppercase mb-1">Passage to Shadow:</Text>
              <Text className="text-white text-xs leading-relaxed">"{currentEx.audio_text}"</Text>
            </View>

            <TouchableOpacity
              onPress={handlePlayAudio}
              className="bg-emerald-600 py-3 rounded-xl items-center flex-row justify-center"
            >
              <Play size={16} color="#FFF" />
              <Text className="text-white font-bold text-xs ml-2">Start Shadowing Run</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
