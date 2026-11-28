import React from "react";
import { View, Text, ScrollView, SafeAreaView, TouchableOpacity } from "react-native";
import { useQuery } from "@tanstack/react-query";
import { getLearnerProfile } from "@english-practice/api-client";
import { useAuthStore } from "../../store/useAuthStore";
import { Award, Zap, Flame, Shield, Check, BookOpen } from "lucide-react-native";

export default function ProgressScreen() {
  const { profile, rewards, setProfile } = useAuthStore();

  const { data, refetch } = useQuery({
    queryKey: ["profile"],
    queryFn: async () => {
      const resp = await getLearnerProfile();
      if (resp.ok && resp.profile) {
        setProfile(resp.profile);
      }
      return resp;
    },
  });

  const p = data?.profile || profile;
  const bands = p?.bands || {
    Listening: 6.5,
    Reading: 6.5,
    Writing: 6.2,
    Speaking: 6.2,
    Grammar: 6.2,
  };

  const mastery = p?.mastery_breakdown || {};
  const xp = rewards?.xp ?? 0;
  const level = rewards?.level ?? 1;
  const levelProgress = rewards?.level_progress ?? 0;
  const levelMax = rewards?.level_max ?? 200;

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View className="mb-5">
          <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">Proficiency & Growth</Text>
          <Text className="text-white text-2xl font-extrabold">Learning Progress</Text>
        </View>

        {/* Level & Band Overview Card */}
        <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-5">
          <View className="flex-row items-center justify-between mb-4">
            <View>
              <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">CEFR Level</Text>
              <Text className="text-indigo-400 text-3xl font-black mt-0.5">{p?.cefr_level || "B2"}</Text>
            </View>
            <View className="h-10 w-[1px] bg-slate-700" />
            <View>
              <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">IELTS Overall</Text>
              <Text className="text-white text-3xl font-black mt-0.5">
                {p?.ielts_overall?.toFixed(1) || "6.5"}
              </Text>
            </View>
            <View className="h-10 w-[1px] bg-slate-700" />
            <View>
              <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">Target Band</Text>
              <Text className="text-amber-400 text-3xl font-black mt-0.5">7.5</Text>
            </View>
          </View>

          {/* XP & Level Bar */}
          <View className="bg-slate-900/80 p-3.5 rounded-2xl">
            <View className="flex-row justify-between items-center mb-1.5">
              <View className="flex-row items-center">
                <Zap size={15} color="#818CF8" />
                <Text className="text-indigo-300 font-bold text-xs ml-1">Level {level}</Text>
              </View>
              <Text className="text-slate-400 text-xs font-medium">
                {levelProgress} / {levelMax} XP to next level
              </Text>
            </View>
            <View className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
              <View
                className="bg-indigo-500 h-full rounded-full"
                style={{ width: `${Math.round((levelProgress / levelMax) * 100)}%` }}
              />
            </View>
          </View>
        </View>

        {/* Sub-Score Bands */}
        <Text className="text-white font-bold text-base mb-3">Skill Sub-Scores (IELTS 1–9)</Text>
        <View className="bg-slate-800 p-4 rounded-3xl border border-slate-700 mb-5">
          {Object.entries(bands).map(([skill, score]) => (
            <View key={skill} className="mb-3 last:mb-0">
              <View className="flex-row justify-between items-center mb-1">
                <Text className="text-slate-300 font-medium text-xs">{skill}</Text>
                <Text className="text-indigo-300 font-bold text-xs">{score.toFixed(1)}</Text>
              </View>
              <View className="w-full bg-slate-900 h-2 rounded-full overflow-hidden">
                <View
                  className="bg-indigo-500 h-full rounded-full"
                  style={{ width: `${Math.round((score / 9) * 100)}%` }}
                />
              </View>
            </View>
          ))}
        </View>

        {/* Bayesian Grammar Mastery Breakdown */}
        <Text className="text-white font-bold text-base mb-3">Grammar Skill Mastery</Text>
        <View className="bg-slate-800 p-4 rounded-3xl border border-slate-700 mb-5">
          {Object.entries(mastery).map(([skill, val]) => (
            <View key={skill} className="mb-3 last:mb-0">
              <View className="flex-row justify-between items-center mb-1">
                <Text className="text-slate-300 font-medium text-xs">{skill}</Text>
                <Text className="text-emerald-400 font-bold text-xs">{val}%</Text>
              </View>
              <View className="w-full bg-slate-900 h-2 rounded-full overflow-hidden">
                <View
                  className="bg-emerald-500 h-full rounded-full"
                  style={{ width: `${Math.max(5, val)}%` }}
                />
              </View>
            </View>
          ))}
        </View>

        {/* Unlockable Badges Grid */}
        <Text className="text-white font-bold text-base mb-3">Badges & Achievements</Text>
        <View className="flex-row flex-wrap justify-between mb-8">
          {(rewards?.badges || []).map((badge, idx) => (
            <View
              key={idx}
              className={`w-[48%] p-4 rounded-2xl border mb-3 ${
                badge.earned
                  ? "bg-indigo-950/50 border-indigo-500/60"
                  : "bg-slate-800/40 border-slate-700/50 opacity-60"
              }`}
            >
              <View className="flex-row items-center justify-between mb-2">
                <Award size={22} color={badge.earned ? "#FBBF24" : "#64748B"} />
                {badge.earned && <Check size={16} color="#34D399" />}
              </View>
              <Text className="text-white font-bold text-xs mb-1">{badge.name}</Text>
              <Text className="text-slate-400 text-[10px] leading-tight">{badge.description}</Text>
            </View>
          ))}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
