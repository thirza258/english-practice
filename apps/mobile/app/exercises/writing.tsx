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
import { PenTool, CheckCircle2, Clock, Sparkles, Send } from "lucide-react-native";

export default function WritingScreen() {
  const [essayText, setEssayText] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [report, setReport] = useState<any | null>(null);

  const words = essayText.trim() ? essayText.trim().split(/\s+/) : [];
  const wordCount = words.length;
  const minWords = 150;

  const handleSubmit = () => {
    if (wordCount < 30) {
      Alert.alert("Response Too Brief", "Please write at least 30 words before requesting evaluation.");
      return;
    }

    setIsSubmitting(true);
    setTimeout(() => {
      setIsSubmitting(false);
      setReport({
        overall_band: 6.5,
        task_response: 6.5,
        coherence_cohesion: 7.0,
        lexical_resource: 6.5,
        grammatical_accuracy: 6.0,
        word_count: wordCount,
        strengths: [
          "Clear position sustained throughout the response.",
          "Good logical progression with cohesive linkers.",
        ],
        corrections: [
          {
            original: "I very like this approach to urban planning.",
            corrected: "I really like this approach to urban planning.",
            more_natural: "I strongly support this approach to urban planning.",
            explanation: "Avoid 'very like'; use 'really like' or an academic verb like 'strongly support'.",
          },
        ],
      });
    }, 1200);
  };

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View className="mb-4">
          <Text className="text-rose-400 text-[10px] font-bold uppercase tracking-wider">
            IELTS Academic Writing Task
          </Text>
          <Text className="text-white text-lg font-bold">Public Transport & Urban Density</Text>
        </View>

        {/* Task Prompt Card */}
        <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-4">
          <Text className="text-slate-200 text-xs leading-relaxed mb-3">
            Some urban planners argue that cities should invest heavily in high-speed rail and cycling paths, while others believe road networks for cars should be prioritized. Discuss both views and give your opinion.
          </Text>
          <View className="flex-row items-center justify-between pt-2 border-t border-slate-700/60">
            <Text className="text-slate-400 text-[10px]">Target: Minimum {minWords} words</Text>
            <Text className="text-slate-400 text-[10px]">Suggested time: 30 mins</Text>
          </View>
        </View>

        {/* Essay Text Area */}
        <View className="bg-slate-800 p-4 rounded-3xl border border-slate-700 mb-4">
          <View className="flex-row items-center justify-between mb-2">
            <Text className="text-slate-300 font-semibold text-xs">Your Written Response</Text>
            <Text
              className={`font-bold text-xs ${
                wordCount >= minWords ? "text-emerald-400" : "text-amber-400"
              }`}
            >
              {wordCount} / {minWords} words
            </Text>
          </View>

          <TextInput
            value={essayText}
            onChangeText={setEssayText}
            placeholder="Type your essay here..."
            placeholderTextColor="#64748B"
            multiline
            className="bg-slate-900 text-white p-4 rounded-2xl border border-slate-700 text-xs min-h-[160px] leading-relaxed"
          />

          <TouchableOpacity
            disabled={isSubmitting || wordCount < 30}
            onPress={handleSubmit}
            className={`mt-4 py-3 rounded-2xl items-center flex-row justify-center ${
              wordCount < 30 ? "bg-slate-700 opacity-60" : "bg-indigo-600"
            }`}
          >
            {isSubmitting ? (
              <ActivityIndicator color="#FFF" size="small" />
            ) : (
              <>
                <Send size={16} color="#FFF" />
                <Text className="text-white font-bold text-xs ml-2">Evaluate My Essay</Text>
              </>
            )}
          </TouchableOpacity>
        </View>

        {/* AI Evaluation Report (PRD §12 & §13) */}
        {report && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-indigo-500/50 mb-8">
            <View className="flex-row justify-between items-center pb-3 border-b border-slate-700 mb-4">
              <View>
                <Text className="text-indigo-400 text-xs font-bold uppercase tracking-wider">Overall Band</Text>
                <Text className="text-white text-3xl font-black mt-0.5">{report.overall_band.toFixed(1)}</Text>
              </View>
              <View className="items-end">
                <Text className="text-slate-400 text-xs">Task Response: {report.task_response.toFixed(1)}</Text>
                <Text className="text-slate-400 text-xs">Coherence: {report.coherence_cohesion.toFixed(1)}</Text>
                <Text className="text-slate-400 text-xs">Lexical: {report.lexical_resource.toFixed(1)}</Text>
                <Text className="text-slate-400 text-xs">Grammar: {report.grammatical_accuracy.toFixed(1)}</Text>
              </View>
            </View>

            {/* Corrections */}
            <Text className="text-white font-bold text-xs uppercase tracking-wider mb-2">Sentence Upgrades</Text>
            {report.corrections.map((c: any, idx: number) => (
              <View key={idx} className="bg-slate-900/90 p-3.5 rounded-2xl border border-slate-700 mb-3">
                <Text className="text-red-300 text-xs line-through mb-1">❌ "{c.original}"</Text>
                <Text className="text-slate-300 text-xs mb-1">✓ Correct: "{c.corrected}"</Text>
                <Text className="text-emerald-300 text-xs font-bold mb-1.5">🌟 More natural: "{c.more_natural}"</Text>
                <Text className="text-slate-400 text-[10px] italic">{c.explanation}</Text>
              </View>
            ))}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
