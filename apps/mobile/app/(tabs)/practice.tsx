import React from "react";
import { View, Text, ScrollView, SafeAreaView, TouchableOpacity } from "react-native";
import { useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { getCoursesList } from "@english-practice/api-client";
import {
  Mic,
  Headphones,
  BookA,
  BookOpen,
  MessageSquare,
  PenTool,
  ChevronRight,
  Sparkles,
} from "lucide-react-native";

export default function PracticeScreen() {
  const router = useRouter();

  const { data: coursesData } = useQuery({
    queryKey: ["courses"],
    queryFn: getCoursesList,
  });

  const courses = coursesData?.courses || [];

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        <View className="mb-5">
          <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">Skill Training</Text>
          <Text className="text-white text-2xl font-extrabold">Practice Hub</Text>
        </View>

        {/* 5 Core Practice Modes */}
        <Text className="text-white font-bold text-base mb-3">Core Modules</Text>

        <TouchableOpacity
          onPress={() => router.push("/exercises/speaking")}
          className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-3 flex-row items-center justify-between"
        >
          <View className="flex-row items-center flex-1 pr-3">
            <View className="w-12 h-12 rounded-2xl bg-indigo-500/20 items-center justify-center mr-3">
              <Mic size={24} color="#818CF8" />
            </View>
            <View className="flex-1">
              <Text className="text-white font-bold text-sm">Speaking Practice</Text>
              <Text className="text-slate-400 text-xs mt-0.5">
                Microphone audio, fluency WPM, filler reduction & IELTS scoring
              </Text>
            </View>
          </View>
          <ChevronRight size={18} color="#94A3B8" />
        </TouchableOpacity>

        <TouchableOpacity
          onPress={() => router.push("/exercises/listening")}
          className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-3 flex-row items-center justify-between"
        >
          <View className="flex-row items-center flex-1 pr-3">
            <View className="w-12 h-12 rounded-2xl bg-emerald-500/20 items-center justify-center mr-3">
              <Headphones size={24} color="#34D399" />
            </View>
            <View className="flex-1">
              <Text className="text-white font-bold text-sm">Listening Practice</Text>
              <Text className="text-slate-400 text-xs mt-0.5">
                Dictation, comprehension, speed variations (0.75x–1.5x)
              </Text>
            </View>
          </View>
          <ChevronRight size={18} color="#94A3B8" />
        </TouchableOpacity>

        <TouchableOpacity
          onPress={() => router.push("/exercises/vocabulary")}
          className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-3 flex-row items-center justify-between"
        >
          <View className="flex-row items-center flex-1 pr-3">
            <View className="w-12 h-12 rounded-2xl bg-amber-500/20 items-center justify-center mr-3">
              <BookA size={24} color="#FBBF24" />
            </View>
            <View className="flex-1">
              <Text className="text-white font-bold text-sm">Vocabulary & SRS</Text>
              <Text className="text-slate-400 text-xs mt-0.5">
                SuperMemo SM-2 spaced repetition cards & sentence builder
              </Text>
            </View>
          </View>
          <ChevronRight size={18} color="#94A3B8" />
        </TouchableOpacity>

        <TouchableOpacity
          onPress={() => router.push("/exercises/grammar")}
          className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-3 flex-row items-center justify-between"
        >
          <View className="flex-row items-center flex-1 pr-3">
            <View className="w-12 h-12 rounded-2xl bg-purple-500/20 items-center justify-center mr-3">
              <Sparkles size={24} color="#C084FC" />
            </View>
            <View className="flex-1">
              <Text className="text-white font-bold text-sm">Grammar Mastery</Text>
              <Text className="text-slate-400 text-xs mt-0.5">
                Targeted drills with "Why was this wrong?" contrast pairs
              </Text>
            </View>
          </View>
          <ChevronRight size={18} color="#94A3B8" />
        </TouchableOpacity>

        <TouchableOpacity
          onPress={() => router.push("/exercises/writing")}
          className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-5 flex-row items-center justify-between"
        >
          <View className="flex-row items-center flex-1 pr-3">
            <View className="w-12 h-12 rounded-2xl bg-rose-500/20 items-center justify-center mr-3">
              <PenTool size={24} color="#FB7185" />
            </View>
            <View className="flex-1">
              <Text className="text-white font-bold text-sm">Writing Practice</Text>
              <Text className="text-slate-400 text-xs mt-0.5">
                Timed IELTS Task 1 & Task 2 band evaluation
              </Text>
            </View>
          </View>
          <ChevronRight size={18} color="#94A3B8" />
        </TouchableOpacity>

        {/* Guided Courses Catalogue */}
        <Text className="text-white font-bold text-base mb-3">Structured Courses (36 Lessons)</Text>
        {courses.map((c) => (
          <TouchableOpacity
            key={c.slug}
            onPress={() => router.push(`/courses/${c.slug}/${c.next_lesson_slug || "present-and-past-participles"}` as any)}
            className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-3"
          >
            <View className="flex-row justify-between items-start mb-1">
              <View className="flex-1 pr-2">
                <View className="flex-row items-center mb-1">
                  <Text className="text-indigo-400 text-[10px] font-bold uppercase tracking-wider mr-2">
                    {c.category} • {c.level}
                  </Text>
                  {c.is_complete && (
                    <Text className="text-emerald-400 text-[10px] font-bold uppercase tracking-wider">✓ Completed</Text>
                  )}
                </View>
                <Text className="text-white font-bold text-sm">{c.title}</Text>
                <Text className="text-slate-400 text-xs mt-1" numberOfLines={2}>
                  {c.description}
                </Text>
              </View>
              <ChevronRight size={18} color="#94A3B8" className="mt-1" />
            </View>

            <View className="mt-3 pt-3 border-t border-slate-700/60 flex-row justify-between items-center">
              <Text className="text-slate-400 text-xs">
                {c.completed_count} / {c.lesson_count} lessons ({c.percent}%)
              </Text>
              <Text className="text-slate-400 text-xs">{c.minutes} mins total</Text>
            </View>
          </TouchableOpacity>
        ))}

        <View className="h-8" />
      </ScrollView>
    </SafeAreaView>
  );
}
