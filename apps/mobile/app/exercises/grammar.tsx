import React, { useState } from "react";
import {
  View,
  Text,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
} from "react-native";
import { useQuery, useMutation } from "@tanstack/react-query";
import { requestJson } from "@english-practice/api-client";
import {
  Sparkles,
  CheckCircle2,
  XCircle,
  HelpCircle,
  RotateCcw,
  BookOpen,
} from "lucide-react-native";

export default function GrammarScreen() {
  const [currentIdx, setCurrentIdx] = useState(0);
  const [selectedOpt, setSelectedOpt] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  const [contrastiveData, setContrastiveData] = useState<any | null>(null);

  // Load diagnostic / grammar items from backend
  const { data, isLoading } = useQuery({
    queryKey: ["grammar-questions"],
    queryFn: () => requestJson<{ ok: boolean; package: { grammar: any[] } }>("/api/v1/assessments/diagnostic/"),
  });

  const questions = data?.package?.grammar || [];
  const currentQ = questions[currentIdx];

  const contrastiveMutation = useMutation({
    mutationFn: async (payload: any) => {
      return requestJson<{ ok: boolean; contrastive: any }>("/api/v1/questions/contrastive/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    onSuccess: (res) => {
      if (res?.ok && res.contrastive) {
        setContrastiveData(res.contrastive);
      }
    },
  });

  const handleCheck = () => {
    if (!selectedOpt || !currentQ) return;
    setChecked(true);

    const isWrong = selectedOpt !== currentQ.correct;
    if (isWrong) {
      // Trigger contrastive explanation
      const selectedText = currentQ.options.find((o: string) => o.startsWith(selectedOpt)) || selectedOpt;
      const correctText = currentQ.options.find((o: string) => o.startsWith(currentQ.correct)) || currentQ.correct;

      contrastiveMutation.mutate({
        question: currentQ.question,
        selected_answer: selectedText,
        correct_answer: correctText,
        topic: currentQ.skill,
        rule: currentQ.rule,
        explanation: currentQ.rule,
      });
    }
  };

  const handleNext = () => {
    setSelectedOpt(null);
    setChecked(false);
    setContrastiveData(null);
    if (currentIdx < questions.length - 1) {
      setCurrentIdx(currentIdx + 1);
    } else {
      Alert.alert("Session Finished", "You have completed all grammar diagnostic items!");
      setCurrentIdx(0);
    }
  };

  if (isLoading) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center">
        <ActivityIndicator size="large" color="#6366F1" />
        <Text className="text-slate-400 text-xs mt-3">Loading adaptive grammar questions...</Text>
      </View>
    );
  }

  if (!currentQ) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center p-6">
        <Text className="text-white font-bold text-lg text-center">No Questions Found</Text>
      </View>
    );
  }

  const isCorrect = checked && selectedOpt === currentQ.correct;
  const isWrong = checked && selectedOpt !== currentQ.correct;

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View className="flex-row items-center justify-between mb-4">
          <View>
            <Text className="text-indigo-400 text-[10px] font-bold uppercase tracking-wider">
              Grammar Skill: {currentQ.skill?.replace("_", " ")}
            </Text>
            <Text className="text-white text-lg font-bold">Item {currentIdx + 1} of {questions.length}</Text>
          </View>
        </View>

        {/* Question Card */}
        <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-5">
          <Text className="text-white text-base font-semibold leading-relaxed mb-4">
            {currentQ.question}
          </Text>

          {/* Options */}
          {currentQ.options.map((opt: string, idx: number) => {
            const letter = opt.substring(0, 1);
            const isSelected = selectedOpt === letter;
            const optIsCorrect = checked && letter === currentQ.correct;
            const optIsWrong = checked && isSelected && letter !== currentQ.correct;

            return (
              <TouchableOpacity
                key={idx}
                disabled={checked}
                onPress={() => setSelectedOpt(letter)}
                className={`p-3.5 mb-2.5 rounded-2xl border flex-row items-center justify-between ${
                  optIsCorrect
                    ? "bg-emerald-950/80 border-emerald-500"
                    : optIsWrong
                    ? "bg-rose-950/80 border-rose-500"
                    : isSelected
                    ? "bg-indigo-950/70 border-indigo-500"
                    : "bg-slate-900/60 border-slate-700/60"
                }`}
              >
                <Text
                  className={`text-xs flex-1 pr-2 ${
                    isSelected ? "text-white font-bold" : "text-slate-300"
                  }`}
                >
                  {opt}
                </Text>
                {optIsCorrect && <CheckCircle2 size={16} color="#34D399" />}
                {optIsWrong && <XCircle size={16} color="#F87171" />}
              </TouchableOpacity>
            );
          })}
        </View>

        {/* Submit or Next Button */}
        {!checked ? (
          <TouchableOpacity
            disabled={!selectedOpt}
            onPress={handleCheck}
            className={`py-3.5 rounded-2xl items-center mb-5 ${
              !selectedOpt ? "bg-slate-700 opacity-60" : "bg-indigo-600"
            }`}
          >
            <Text className="text-white font-bold text-sm">Check Answer</Text>
          </TouchableOpacity>
        ) : (
          <TouchableOpacity
            onPress={handleNext}
            className="bg-indigo-600 py-3.5 rounded-2xl items-center mb-5"
          >
            <Text className="text-white font-bold text-sm">Next Question</Text>
          </TouchableOpacity>
        )}

        {/* Contrastive Explanation Card (PRD §11 & §13) */}
        {checked && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-8">
            <View className="flex-row items-center mb-2">
              <Sparkles size={16} color="#818CF8" />
              <Text className="text-indigo-400 font-bold text-xs uppercase tracking-wider ml-1.5">
                Rule & Explanation
              </Text>
            </View>
            <Text className="text-slate-300 text-xs leading-relaxed mb-4">{currentQ.rule}</Text>

            {contrastiveData && (
              <View className="bg-slate-900/90 p-4 rounded-2xl border border-slate-700">
                <Text className="text-amber-400 font-bold text-xs uppercase tracking-wider mb-2">
                  Minimal Contrast Pair
                </Text>
                <Text className="text-red-300 text-xs line-through mb-1">
                  ❌ {contrastiveData.incorrect_example || "Incorrect usage"}
                </Text>
                <Text className="text-emerald-300 text-xs font-semibold">
                  ✓ {contrastiveData.correct_example || "Correct usage"}
                </Text>
                {contrastiveData.explanation && (
                  <Text className="text-slate-400 text-[10px] mt-2 italic">
                    {contrastiveData.explanation}
                  </Text>
                )}
              </View>
            )}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
