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
import { useQuery, useMutation } from "@tanstack/react-query";
import {
  getVocabularyCards,
  submitVocabularySentence,
  recordSkillReview,
} from "@english-practice/api-client";
import {
  BookA,
  Sparkles,
  Volume2,
  CheckCircle2,
  AlertTriangle,
  RotateCcw,
  Send,
  ArrowRight,
} from "lucide-react-native";
import { speechProvider } from "../../services/audio/SpeechProvider";
import { useOfflineQueueStore } from "../../store/useOfflineQueueStore";

export default function VocabularyScreen() {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [showAnswer, setShowAnswer] = useState(false);
  const [userSentence, setUserSentence] = useState("");
  const [evalResult, setEvalResult] = useState<any | null>(null);

  const { addAction } = useOfflineQueueStore();

  const { data, isLoading } = useQuery({
    queryKey: ["vocab-cards"],
    queryFn: () => getVocabularyCards(undefined, 10),
  });

  const cards = data?.cards || [];
  const currentCard = cards[currentIndex];

  const sentenceMutation = useMutation({
    mutationFn: async () => {
      if (!currentCard || !userSentence.trim()) return;
      return submitVocabularySentence(currentCard.word, userSentence);
    },
    onSuccess: (data) => {
      if (data?.evaluation) {
        setEvalResult(data.evaluation);
      }
    },
    onError: (err) => {
      // Enqueue offline action if network fails
      if (currentCard) {
        addAction({
          id: `vocab_${Date.now()}`,
          type: "SUBMIT_VOCAB_EXAMPLE",
          payload: { word: currentCard.word, sentence: userSentence },
          createdAt: new Date().toISOString(),
        });
        Alert.alert("Offline Mode", "Your example sentence was saved and will be synced when you are online.");
      }
    },
  });

  const handleRate = async (rating: "again" | "hard" | "good" | "easy") => {
    if (currentCard) {
      try {
        await recordSkillReview(currentCard.word, rating);
      } catch (err) {
        // Enqueue offline SRS review
        addAction({
          id: `srs_${Date.now()}`,
          type: "RECORD_SRS_REVIEW",
          payload: { skill: currentCard.word, rating },
          createdAt: new Date().toISOString(),
        });
      }
    }

    setShowAnswer(false);
    setUserSentence("");
    setEvalResult(null);
    if (currentIndex < cards.length - 1) {
      setCurrentIndex(currentIndex + 1);
    } else {
      Alert.alert("Review Complete!", "You have reviewed all due vocabulary items.");
      setCurrentIndex(0);
    }
  };

  const handleSpeak = (text: string) => {
    speechProvider.synthesize(text, { rate: 0.9 });
  };

  if (isLoading) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center">
        <ActivityIndicator size="large" color="#6366F1" />
        <Text className="text-slate-400 text-xs mt-3">Loading SRS vocabulary deck...</Text>
      </View>
    );
  }

  if (!currentCard) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center p-6">
        <BookA size={48} color="#6366F1" className="mb-4" />
        <Text className="text-white font-bold text-lg text-center">No Cards Due for Review</Text>
        <Text className="text-slate-400 text-xs text-center mt-2">
          Your spaced repetition interval is up to date. Check back tomorrow!
        </Text>
      </View>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        {/* Progress indicator */}
        <View className="flex-row items-center justify-between mb-4">
          <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">
            Card {currentIndex + 1} of {cards.length}
          </Text>
          <View className="bg-indigo-950 px-2.5 py-1 rounded-full border border-indigo-500/50">
            <Text className="text-indigo-300 font-bold text-[10px]">{currentCard.ielts_topic}</Text>
          </View>
        </View>

        {/* Word Flashcard */}
        <View className="bg-slate-800 p-6 rounded-3xl border border-slate-700 shadow-xl mb-5">
          <View className="flex-row justify-between items-start mb-2">
            <View>
              <Text className="text-white text-3xl font-extrabold">{currentCard.word}</Text>
              <Text className="text-indigo-400 text-sm italic mt-0.5">{currentCard.part_of_speech} • CEFR {currentCard.cefr}</Text>
            </View>
            <TouchableOpacity
              onPress={() => handleSpeak(currentCard.word)}
              className="w-10 h-10 rounded-full bg-slate-700 items-center justify-center"
            >
              <Volume2 size={20} color="#A5B4FC" />
            </TouchableOpacity>
          </View>

          {!showAnswer ? (
            <TouchableOpacity
              onPress={() => setShowAnswer(true)}
              className="bg-indigo-600/30 border border-indigo-500/40 py-3 rounded-2xl items-center mt-6"
            >
              <Text className="text-indigo-300 font-bold text-sm">Tap to Reveal Meaning & Context</Text>
            </TouchableOpacity>
          ) : (
            <View className="mt-4 pt-4 border-t border-slate-700/80">
              <Text className="text-slate-200 text-sm leading-relaxed mb-4">{currentCard.definition}</Text>

              {/* Collocations */}
              <Text className="text-amber-400 font-bold text-xs uppercase tracking-wider mb-2">
                Natural Collocations
              </Text>
              <View className="flex-row flex-wrap mb-4">
                {currentCard.collocations.map((c, idx) => (
                  <View key={idx} className="bg-slate-900/80 px-3 py-1.5 rounded-xl mr-2 mb-2 border border-slate-700/60">
                    <Text className="text-slate-300 text-xs font-medium">{c}</Text>
                  </View>
                ))}
              </View>

              {/* Common Mistakes */}
              {currentCard.common_mistakes.map((m, idx) => (
                <View key={idx} className="bg-slate-900/90 p-3.5 rounded-2xl border border-slate-700 mb-4">
                  <View className="flex-row items-center mb-1">
                    <AlertTriangle size={14} color="#F87171" />
                    <Text className="text-red-400 text-xs font-bold ml-1.5">Common Misconception</Text>
                  </View>
                  <Text className="text-red-300 text-xs line-through">❌ {m.incorrect}</Text>
                  <Text className="text-emerald-300 text-xs font-semibold mt-0.5">✓ {m.correct}</Text>
                  <Text className="text-slate-400 text-[10px] mt-1">{m.reason}</Text>
                </View>
              ))}

              {/* Example sentence */}
              <View className="bg-indigo-950/40 p-3.5 rounded-2xl border border-indigo-500/30">
                <Text className="text-indigo-300 text-xs font-semibold mb-1">Example in Context:</Text>
                <Text className="text-slate-200 text-xs italic">"{currentCard.example_sentence}"</Text>
              </View>
            </View>
          )}
        </View>

        {/* Context Sentence Drill */}
        {showAnswer && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-5">
            <View className="flex-row items-center mb-2">
              <Sparkles size={16} color="#818CF8" />
              <Text className="text-indigo-400 font-bold text-xs uppercase tracking-wider ml-1.5">
                Practice in Context
              </Text>
            </View>
            <Text className="text-slate-300 text-xs mb-3">
              Write a sentence using <Text className="font-bold text-white">"{currentCard.word}"</Text> and its natural collocations:
            </Text>

            <TextInput
              value={userSentence}
              onChangeText={setUserSentence}
              placeholder="e.g. New policies were introduced to mitigate..."
              placeholderTextColor="#64748B"
              multiline
              className="bg-slate-900 text-white p-3.5 rounded-2xl border border-slate-700 text-xs min-h-[70px] mb-3"
            />

            <TouchableOpacity
              disabled={sentenceMutation.isPending || !userSentence.trim()}
              onPress={() => sentenceMutation.mutate()}
              className={`flex-row items-center justify-center py-2.5 px-4 rounded-xl ${
                !userSentence.trim() ? "bg-slate-700 opacity-60" : "bg-indigo-600"
              }`}
            >
              {sentenceMutation.isPending ? (
                <ActivityIndicator color="#FFF" size="small" />
              ) : (
                <>
                  <Send size={14} color="#FFF" />
                  <Text className="text-white font-bold text-xs ml-1.5">Evaluate My Sentence</Text>
                </>
              )}
            </TouchableOpacity>

            {evalResult && (
              <View
                className={`mt-3 p-3.5 rounded-2xl border ${
                  evalResult.valid
                    ? "bg-emerald-950/40 border-emerald-500/40"
                    : "bg-amber-950/40 border-amber-500/40"
                }`}
              >
                <View className="flex-row items-center mb-1">
                  {evalResult.valid ? (
                    <CheckCircle2 size={16} color="#34D399" />
                  ) : (
                    <AlertTriangle size={16} color="#FBBF24" />
                  )}
                  <Text
                    className={`font-bold text-xs ml-1.5 ${
                      evalResult.valid ? "text-emerald-300" : "text-amber-300"
                    }`}
                  >
                    {evalResult.valid ? "Great Contextual Usage!" : "Sentence Feedback"}
                  </Text>
                </View>
                <Text className="text-slate-300 text-xs leading-relaxed">{evalResult.feedback}</Text>
              </View>
            )}
          </View>
        )}

        {/* SuperMemo SM-2 Rating Buttons */}
        {showAnswer && (
          <View className="mb-8">
            <Text className="text-slate-400 text-xs font-semibold text-center mb-3">
              How well did you remember this word?
            </Text>
            <View className="flex-row justify-between">
              <TouchableOpacity
                onPress={() => handleRate("again")}
                className="w-[23%] bg-rose-950/80 border border-rose-500/50 py-3 rounded-2xl items-center"
              >
                <Text className="text-rose-300 font-bold text-xs">Again</Text>
                <Text className="text-rose-400 text-[10px]">1 day</Text>
              </TouchableOpacity>

              <TouchableOpacity
                onPress={() => handleRate("hard")}
                className="w-[23%] bg-amber-950/80 border border-amber-500/50 py-3 rounded-2xl items-center"
              >
                <Text className="text-amber-300 font-bold text-xs">Hard</Text>
                <Text className="text-amber-400 text-[10px]">3 days</Text>
              </TouchableOpacity>

              <TouchableOpacity
                onPress={() => handleRate("good")}
                className="w-[23%] bg-indigo-950/80 border border-indigo-500/50 py-3 rounded-2xl items-center"
              >
                <Text className="text-indigo-300 font-bold text-xs">Good</Text>
                <Text className="text-indigo-400 text-[10px]">7 days</Text>
              </TouchableOpacity>

              <TouchableOpacity
                onPress={() => handleRate("easy")}
                className="w-[23%] bg-emerald-950/80 border border-emerald-500/50 py-3 rounded-2xl items-center"
              >
                <Text className="text-emerald-300 font-bold text-xs">Easy</Text>
                <Text className="text-emerald-400 text-[10px]">14 days</Text>
              </TouchableOpacity>
            </View>
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
