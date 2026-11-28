import React, { useState } from "react";
import {
  View,
  Text,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  RefreshControl,
  ActivityIndicator,
} from "react-native";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import {
  Flame,
  Clock,
  Sparkles,
  ArrowRight,
  Mic,
  Headphones,
  BookA,
  CheckCircle2,
  XCircle,
  Play,
  RotateCcw,
} from "lucide-react-native";
import {
  getDailyChallenge,
  submitDailyChallenge,
  getLearnerProfile,
  getCoursesList,
} from "@english-practice/api-client";
import { useAuthStore } from "../../store/useAuthStore";

export default function HomeScreen() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { profile, rewards, setProfile, setRewards } = useAuthStore();
  const [selectedAnswer, setSelectedAnswer] = useState<number | null>(null);
  const [showExplanation, setShowExplanation] = useState(false);

  // Queries
  const {
    data: dailyData,
    isLoading: isDailyLoading,
    refetch: refetchDaily,
  } = useQuery({
    queryKey: ["daily-challenge"],
    queryFn: getDailyChallenge,
  });

  const {
    data: coursesData,
    isLoading: isCoursesLoading,
    refetch: refetchCourses,
  } = useQuery({
    queryKey: ["courses"],
    queryFn: getCoursesList,
  });

  const { refetch: refetchProfile } = useQuery({
    queryKey: ["profile"],
    queryFn: async () => {
      const resp = await getLearnerProfile();
      if (resp.ok && resp.profile) {
        setProfile(resp.profile);
      }
      return resp;
    },
  });

  // Daily Challenge Submit Mutation
  const challengeMutation = useMutation({
    mutationFn: submitDailyChallenge,
    onSuccess: (data) => {
      setShowExplanation(true);
      if (data.learning) {
        setRewards(data.learning);
      }
      queryClient.invalidateQueries({ queryKey: ["daily-challenge"] });
    },
  });

  const onRefresh = async () => {
    await Promise.all([refetchDaily(), refetchCourses(), refetchProfile()]);
  };

  const streakCount = rewards?.streak ?? 0;
  const currentLevel = rewards?.level ?? 1;
  const targetMinutes = 20;
  const minutesPracticed = Math.min(20, (rewards?.completed_lessons ?? 0) * 15 + (rewards?.daily_count ?? 0) * 5);
  const progressPercent = Math.min(100, Math.round((minutesPracticed / targetMinutes) * 100));

  const challenge = dailyData?.challenge;
  const alreadySolved = dailyData?.already_solved || showExplanation;

  // Next course to resume
  const firstIncompleteCourse = coursesData?.courses?.find((c) => !c.is_complete);
  const nextLessonSlug = firstIncompleteCourse?.next_lesson_slug || "present-and-past-participles";
  const nextCourseSlug = firstIncompleteCourse?.slug || "participles";

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView
        className="flex-1 px-5 pt-3"
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl refreshing={isDailyLoading || isCoursesLoading} onRefresh={onRefresh} tintColor="#818CF8" />
        }
      >
        {/* Header Bar */}
        <View className="flex-row items-center justify-between mb-5">
          <View>
            <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">Welcome back</Text>
            <Text className="text-white text-2xl font-extrabold">English Practice</Text>
          </View>
          <View className="flex-row items-center bg-slate-800/90 px-3.5 py-1.5 rounded-full border border-slate-700">
            <Flame size={18} color="#F97316" />
            <Text className="text-orange-400 font-bold ml-1.5 text-sm">{streakCount}d streak</Text>
          </View>
        </View>

        {/* Daily Goal Card */}
        <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700/80 mb-5 shadow-lg">
          <View className="flex-row justify-between items-center mb-2">
            <View className="flex-row items-center">
              <Clock size={16} color="#818CF8" />
              <Text className="text-indigo-400 font-bold text-xs uppercase tracking-wider ml-1.5">Today's Progress</Text>
            </View>
            <Text className="text-slate-300 font-semibold text-sm">
              {minutesPracticed} / {targetMinutes} min
            </Text>
          </View>

          <View className="w-full bg-slate-900 h-3 rounded-full overflow-hidden my-2">
            <View className="bg-indigo-500 h-full rounded-full" style={{ width: `${progressPercent}%` }} />
          </View>

          <View className="flex-row justify-between items-center mt-1">
            <Text className="text-slate-400 text-xs">{progressPercent}% of daily practice goal</Text>
            <Text className="text-indigo-300 text-xs font-bold">Level {currentLevel} Learner</Text>
          </View>
        </View>

        {/* Quick Practice Modules */}
        <Text className="text-white font-bold text-lg mb-3">Quick Practice</Text>
        <View className="flex-row justify-between mb-5">
          <TouchableOpacity
            onPress={() => router.push("/exercises/speaking")}
            className="w-[31%] bg-slate-800 p-4 rounded-2xl border border-slate-700 items-center"
          >
            <View className="w-10 h-10 rounded-full bg-indigo-500/20 items-center justify-center mb-2">
              <Mic size={20} color="#818CF8" />
            </View>
            <Text className="text-white font-semibold text-xs text-center">Speaking</Text>
            <Text className="text-slate-400 text-[10px] text-center mt-0.5">AI Audio</Text>
          </TouchableOpacity>

          <TouchableOpacity
            onPress={() => router.push("/exercises/listening")}
            className="w-[31%] bg-slate-800 p-4 rounded-2xl border border-slate-700 items-center"
          >
            <View className="w-10 h-10 rounded-full bg-emerald-500/20 items-center justify-center mb-2">
              <Headphones size={20} color="#34D399" />
            </View>
            <Text className="text-white font-semibold text-xs text-center">Listening</Text>
            <Text className="text-slate-400 text-[10px] text-center mt-0.5">Speed Drills</Text>
          </TouchableOpacity>

          <TouchableOpacity
            onPress={() => router.push("/exercises/vocabulary")}
            className="w-[31%] bg-slate-800 p-4 rounded-2xl border border-slate-700 items-center"
          >
            <View className="w-10 h-10 rounded-full bg-amber-500/20 items-center justify-center mb-2">
              <BookA size={20} color="#FBBF24" />
            </View>
            <Text className="text-white font-semibold text-xs text-center">Vocab SRS</Text>
            <Text className="text-slate-400 text-[10px] text-center mt-0.5">Flashcards</Text>
          </TouchableOpacity>
        </View>

        {/* Continue Learning Banner */}
        {firstIncompleteCourse && (
          <View className="bg-indigo-950/60 p-5 rounded-3xl border border-indigo-500/40 mb-5">
            <View className="flex-row justify-between items-start mb-2">
              <View className="flex-1 pr-2">
                <Text className="text-indigo-400 text-xs font-bold uppercase tracking-wider mb-1">Continue Course</Text>
                <Text className="text-white text-lg font-bold">{firstIncompleteCourse.title}</Text>
                <Text className="text-slate-300 text-xs mt-1" numberOfLines={2}>
                  {firstIncompleteCourse.description}
                </Text>
              </View>
            </View>

            <TouchableOpacity
              onPress={() => router.push(`/courses/${nextCourseSlug}/${nextLessonSlug}` as any)}
              className="bg-indigo-600 flex-row items-center justify-center py-3 px-4 rounded-xl mt-3"
            >
              <Play size={16} color="#FFF" />
              <Text className="text-white font-bold text-sm ml-2">Resume Next Lesson</Text>
            </TouchableOpacity>
          </View>
        )}

        {/* AI Recommended Practice */}
        <View className="bg-slate-800/80 p-5 rounded-3xl border border-slate-700/80 mb-5">
          <View className="flex-row items-center mb-2">
            <Sparkles size={18} color="#A78BFA" />
            <Text className="text-purple-400 font-bold text-xs uppercase tracking-wider ml-2">
              AI Recommendation
            </Text>
          </View>
          <Text className="text-white font-bold text-base mb-1">
            Focus: {profile?.critical_weakness || "Articles & Tenses"}
          </Text>
          <Text className="text-slate-400 text-xs mb-3">
            {profile?.recommended_next || "Practice contrastive error pairs to avoid common academic slips."}
          </Text>
          <TouchableOpacity
            onPress={() => router.push("/exercises/grammar")}
            className="flex-row items-center justify-between bg-slate-700/60 py-2.5 px-4 rounded-xl border border-slate-600/50"
          >
            <Text className="text-indigo-300 font-semibold text-xs">Start Adaptive Grammar Drill</Text>
            <ArrowRight size={14} color="#A5B4FC" />
          </TouchableOpacity>
        </View>

        {/* Daily Challenge Card */}
        {challenge && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-8">
            <View className="flex-row justify-between items-center mb-3">
              <View className="flex-row items-center">
                <Text className="text-amber-400 font-bold text-xs uppercase tracking-wider">Word of the Day</Text>
              </View>
              <Text className="text-slate-400 text-xs font-medium">Daily +15 XP</Text>
            </View>

            <View className="bg-slate-900/80 p-4 rounded-2xl mb-4">
              <View className="flex-row items-baseline mb-1">
                <Text className="text-white font-black text-xl mr-2">{challenge.word}</Text>
                <Text className="text-indigo-400 text-xs italic">{challenge.word_class}</Text>
              </View>
              <Text className="text-slate-300 text-xs leading-relaxed">{challenge.meaning}</Text>
              <Text className="text-slate-400 text-xs italic mt-2">"{challenge.example}"</Text>
            </View>

            <Text className="text-white font-semibold text-sm mb-3">{challenge.question.prompt}</Text>

            {challenge.question.options.map((opt, idx) => {
              const isSelected = selectedAnswer === idx;
              return (
                <TouchableOpacity
                  key={idx}
                  disabled={alreadySolved || challengeMutation.isPending}
                  onPress={() => setSelectedAnswer(idx)}
                  className={`p-3.5 mb-2 rounded-xl border flex-row items-center justify-between ${
                    isSelected
                      ? "bg-indigo-950/70 border-indigo-500"
                      : "bg-slate-900/60 border-slate-700/60"
                  }`}
                >
                  <Text className={`text-xs flex-1 pr-2 ${isSelected ? "text-indigo-200 font-semibold" : "text-slate-300"}`}>
                    {opt}
                  </Text>
                </TouchableOpacity>
              );
            })}

            {!alreadySolved && (
              <TouchableOpacity
                disabled={selectedAnswer === null || challengeMutation.isPending}
                onPress={() => {
                  if (selectedAnswer !== null && dailyData?.date) {
                    challengeMutation.mutate({
                      date: dailyData.date,
                      answer: selectedAnswer,
                    });
                  }
                }}
                className={`py-3 rounded-xl items-center mt-2 ${
                  selectedAnswer === null ? "bg-slate-700 opacity-60" : "bg-indigo-600"
                }`}
              >
                {challengeMutation.isPending ? (
                  <ActivityIndicator color="#FFF" size="small" />
                ) : (
                  <Text className="text-white font-bold text-xs">Check Today's Answer</Text>
                )}
              </TouchableOpacity>
            )}

            {alreadySolved && (
              <View className="mt-3 bg-emerald-950/40 p-3.5 rounded-xl border border-emerald-500/40 flex-row items-center">
                <CheckCircle2 size={16} color="#34D399" className="mr-2" />
                <Text className="text-emerald-200 text-xs flex-1 ml-2">
                  Completed for today! Streak active and XP credited.
                </Text>
              </View>
            )}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
