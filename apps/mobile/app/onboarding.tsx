import React, { useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  SafeAreaView,
  ActivityIndicator,
  Alert,
} from "react-native";
import { useRouter } from "expo-router";
import { useAuthStore } from "../store/useAuthStore";
import { Check, ChevronRight, Sparkles, BookOpen, Clock, Target } from "lucide-react-native";

const LEVELS = [
  { id: "A1", label: "Beginner", desc: "Basic vocabulary & simple sentences" },
  { id: "A2", label: "Elementary", desc: "Everyday routines & familiar topics" },
  { id: "B1", label: "Intermediate", desc: "Conversations & clear explanations" },
  { id: "B2", label: "Upper Intermediate", desc: "Fluid discussions & complex texts" },
  { id: "C1", label: "Advanced", desc: "Academic, professional & nuanced English" },
];

const GOALS = [
  "Ace IELTS Academic / General",
  "Improve Speaking & Fluency",
  "Career & Job Interviews",
  "Everyday Conversational English",
  "Grammar & Accurate Writing",
];

const SKILL_PRIORITIES = [
  { id: "Speaking", label: "Speaking & Pronunciation" },
  { id: "Listening", label: "Listening & Comprehension" },
  { id: "Vocabulary", label: "Contextual Vocabulary & SRS" },
  { id: "Grammar", label: "Grammar & Sentence Mastery" },
  { id: "Writing", label: "Academic & Professional Writing" },
];

const TARGET_MINUTES = [10, 15, 20, 30];

export default function OnboardingScreen() {
  const router = useRouter();
  const { completeOnboarding, isLoading } = useAuthStore();

  const [step, setStep] = useState(1);
  const [selectedLevel, setSelectedLevel] = useState("B2");
  const [selectedGoal, setSelectedGoal] = useState("Ace IELTS Academic / General");
  const [priorities, setPriorities] = useState<string[]>(["Speaking", "Listening", "Vocabulary"]);
  const [targetMinutes, setTargetMinutes] = useState(20);

  const togglePriority = (skill: string) => {
    if (priorities.includes(skill)) {
      if (priorities.length > 1) {
        setPriorities(priorities.filter((p) => p !== skill));
      }
    } else {
      setPriorities([...priorities, skill]);
    }
  };

  const handleFinish = async () => {
    try {
      await completeOnboarding({
        cefr_level: selectedLevel,
        learning_goal: selectedGoal,
        daily_practice_target: targetMinutes,
        priorities,
        target_band: selectedLevel === "C1" ? 8.0 : selectedLevel === "B2" ? 7.0 : 6.0,
      });
      router.replace("/(tabs)");
    } catch (err: any) {
      Alert.alert("Onboarding Error", err?.message || "Could not save onboarding preferences.");
    }
  };

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <View className="flex-1 px-6 pt-4 pb-8">
        {/* Progress Bar */}
        <View className="flex-row items-center justify-between mb-6">
          <View className="flex-row items-center space-x-2">
            <Sparkles size={20} color="#818CF8" />
            <Text className="text-white font-bold text-lg">Personalize Your Practice</Text>
          </View>
          <Text className="text-slate-400 font-medium">Step {step} of 4</Text>
        </View>

        <View className="w-full bg-slate-800 h-2 rounded-full mb-8 overflow-hidden">
          <View
            className="bg-indigo-500 h-full rounded-full"
            style={{ width: `${(step / 4) * 100}%` }}
          />
        </View>

        <ScrollView className="flex-1" showsVerticalScrollIndicator={false}>
          {/* STEP 1: Level Picker */}
          {step === 1 && (
            <View>
              <Text className="text-2xl font-bold text-white mb-2">What is your English level?</Text>
              <Text className="text-slate-400 mb-6">We will adapt your daily sessions to match your skills.</Text>

              {LEVELS.map((item) => {
                const isSelected = selectedLevel === item.id;
                return (
                  <TouchableOpacity
                    key={item.id}
                    onPress={() => setSelectedLevel(item.id)}
                    className={`p-4 mb-3 rounded-2xl border flex-row items-center justify-between ${
                      isSelected
                        ? "bg-indigo-950/60 border-indigo-500"
                        : "bg-slate-800/80 border-slate-700"
                    }`}
                  >
                    <View className="flex-1 pr-3">
                      <View className="flex-row items-center mb-1">
                        <Text className="text-indigo-400 font-bold mr-2 text-sm">{item.id}</Text>
                        <Text className="text-white font-semibold text-base">{item.label}</Text>
                      </View>
                      <Text className="text-slate-400 text-xs">{item.desc}</Text>
                    </View>
                    <View
                      className={`w-6 h-6 rounded-full border items-center justify-center ${
                        isSelected ? "bg-indigo-500 border-indigo-500" : "border-slate-600"
                      }`}
                    >
                      {isSelected && <Check size={14} color="#FFF" />}
                    </View>
                  </TouchableOpacity>
                );
              })}
            </View>
          )}

          {/* STEP 2: Goal Picker */}
          {step === 2 && (
            <View>
              <Text className="text-2xl font-bold text-white mb-2">What is your primary goal?</Text>
              <Text className="text-slate-400 mb-6">Your daily recommendations will focus on this objective.</Text>

              {GOALS.map((goal) => {
                const isSelected = selectedGoal === goal;
                return (
                  <TouchableOpacity
                    key={goal}
                    onPress={() => setSelectedGoal(goal)}
                    className={`p-4 mb-3 rounded-2xl border flex-row items-center justify-between ${
                      isSelected
                        ? "bg-indigo-950/60 border-indigo-500"
                        : "bg-slate-800/80 border-slate-700"
                    }`}
                  >
                    <View className="flex-row items-center flex-1 pr-3">
                      <Target size={18} color={isSelected ? "#818CF8" : "#94A3B8"} className="mr-3" />
                      <Text className="text-white font-medium text-base ml-2">{goal}</Text>
                    </View>
                    <View
                      className={`w-6 h-6 rounded-full border items-center justify-center ${
                        isSelected ? "bg-indigo-500 border-indigo-500" : "border-slate-600"
                      }`}
                    >
                      {isSelected && <Check size={14} color="#FFF" />}
                    </View>
                  </TouchableOpacity>
                );
              })}
            </View>
          )}

          {/* STEP 3: Priorities Multi-Select */}
          {step === 3 && (
            <View>
              <Text className="text-2xl font-bold text-white mb-2">What do you want to improve?</Text>
              <Text className="text-slate-400 mb-6">Select all skills you want to prioritize.</Text>

              {SKILL_PRIORITIES.map((skill) => {
                const isSelected = priorities.includes(skill.id);
                return (
                  <TouchableOpacity
                    key={skill.id}
                    onPress={() => togglePriority(skill.id)}
                    className={`p-4 mb-3 rounded-2xl border flex-row items-center justify-between ${
                      isSelected
                        ? "bg-indigo-950/60 border-indigo-500"
                        : "bg-slate-800/80 border-slate-700"
                    }`}
                  >
                    <View className="flex-row items-center flex-1 pr-3">
                      <BookOpen size={18} color={isSelected ? "#818CF8" : "#94A3B8"} className="mr-3" />
                      <Text className="text-white font-medium text-base ml-2">{skill.label}</Text>
                    </View>
                    <View
                      className={`w-6 h-6 rounded-md border items-center justify-center ${
                        isSelected ? "bg-indigo-500 border-indigo-500" : "border-slate-600"
                      }`}
                    >
                      {isSelected && <Check size={14} color="#FFF" />}
                    </View>
                  </TouchableOpacity>
                );
              })}
            </View>
          )}

          {/* STEP 4: Daily Practice Target */}
          {step === 4 && (
            <View>
              <Text className="text-2xl font-bold text-white mb-2">Daily Practice Goal</Text>
              <Text className="text-slate-400 mb-6">Short, consistent daily habits build lasting English fluency.</Text>

              <View className="flex-row flex-wrap justify-between">
                {TARGET_MINUTES.map((min) => {
                  const isSelected = targetMinutes === min;
                  return (
                    <TouchableOpacity
                      key={min}
                      onPress={() => setTargetMinutes(min)}
                      className={`w-[48%] p-6 mb-4 rounded-3xl border items-center justify-center ${
                        isSelected
                          ? "bg-indigo-950/80 border-indigo-500"
                          : "bg-slate-800/80 border-slate-700"
                      }`}
                    >
                      <Clock size={28} color={isSelected ? "#818CF8" : "#94A3B8"} className="mb-2" />
                      <Text className="text-3xl font-extrabold text-white mt-1">{min}</Text>
                      <Text className="text-slate-400 text-xs mt-1">minutes / day</Text>
                    </TouchableOpacity>
                  );
                })}
              </View>

              <View className="bg-slate-800/40 p-4 rounded-2xl border border-slate-700/60 mt-4">
                <Text className="text-slate-300 text-sm">
                  💡 Tip: Practicing {targetMinutes} minutes every day yields better vocabulary retention and speaking confidence than cramming once a week.
                </Text>
              </View>
            </View>
          )}
        </ScrollView>

        {/* Bottom Navigation Buttons */}
        <View className="pt-4 flex-row justify-between items-center">
          {step > 1 ? (
            <TouchableOpacity
              onPress={() => setStep(step - 1)}
              className="px-6 py-4 rounded-2xl bg-slate-800"
            >
              <Text className="text-slate-300 font-semibold">Back</Text>
            </TouchableOpacity>
          ) : (
            <View className="w-16" />
          )}

          <TouchableOpacity
            onPress={() => {
              if (step < 4) {
                setStep(step + 1);
              } else {
                handleFinish();
              }
            }}
            disabled={isLoading}
            className="flex-row items-center bg-indigo-600 px-8 py-4 rounded-2xl"
          >
            {isLoading ? (
              <ActivityIndicator color="#FFF" />
            ) : (
              <>
                <Text className="text-white font-bold text-base mr-2">
                  {step === 4 ? "Start Practicing" : "Continue"}
                </Text>
                <ChevronRight size={18} color="#FFF" />
              </>
            )}
          </TouchableOpacity>
        </View>
      </View>
    </SafeAreaView>
  );
}
