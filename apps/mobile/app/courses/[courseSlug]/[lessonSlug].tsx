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
import { useLocalSearchParams, useRouter } from "expo-router";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  getCourseLessonDetail,
  submitCourseLesson,
} from "@english-practice/api-client";
import {
  BookOpen,
  CheckCircle2,
  XCircle,
  Sparkles,
  ArrowRight,
  ArrowLeft,
  Check,
} from "lucide-react-native";
import { useAuthStore } from "../../../store/useAuthStore";

export default function CourseLessonScreen() {
  const { courseSlug, lessonSlug } = useLocalSearchParams<{
    courseSlug: string;
    lessonSlug: string;
  }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { setRewards } = useAuthStore();

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [draft, setDraft] = useState("");
  const [reviewed, setReviewed] = useState(false);
  const [submissionResult, setSubmissionResult] = useState<any | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["lesson", courseSlug, lessonSlug],
    queryFn: () => getCourseLessonDetail(courseSlug as string, lessonSlug as string),
    enabled: !!courseSlug && !!lessonSlug,
  });

  const submitMutation = useMutation({
    mutationFn: async () => {
      return submitCourseLesson(courseSlug as string, lessonSlug as string, {
        draft,
        answers,
        reviewed,
        practised_aloud: true,
      });
    },
    onSuccess: (res) => {
      setSubmissionResult(res);
      if (res.learning) {
        setRewards(res.learning);
      }
      queryClient.invalidateQueries({ queryKey: ["courses"] });
      queryClient.invalidateQueries({ queryKey: ["lesson", courseSlug, lessonSlug] });
    },
    onError: (err: any) => {
      Alert.alert("Submission Error", err?.message || "Could not save lesson progress.");
    },
  });

  if (isLoading || !data?.lesson) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center">
        <ActivityIndicator size="large" color="#6366F1" />
        <Text className="text-slate-400 text-xs mt-3">Loading lesson content...</Text>
      </View>
    );
  }

  const lesson = data.lesson;
  const wordCount = draft.trim() ? draft.trim().split(/\s+/).length : 0;
  const minWords = lesson.assignment?.min_words ?? 20;

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        {/* Course & Lesson Header */}
        <View className="mb-4">
          <Text className="text-indigo-400 text-xs font-bold uppercase tracking-wider">
            {data.course_title} • Lesson {data.lesson_number} of {data.total_lessons}
          </Text>
          <Text className="text-white text-2xl font-extrabold mt-1">{lesson.title}</Text>
          <Text className="text-slate-400 text-xs mt-1">Goal: {lesson.goal}</Text>
        </View>

        {/* Lesson Theory Sections */}
        {lesson.sections.map((sec, idx) => (
          <View key={idx} className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-4">
            <Text className="text-indigo-300 font-bold text-sm mb-2">{sec.title}</Text>
            <Text className="text-slate-200 text-xs leading-relaxed">{sec.text}</Text>
          </View>
        ))}

        {/* Worked Example */}
        {lesson.example && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-5">
            <Text className="text-amber-400 font-bold text-xs uppercase tracking-wider mb-2">
              Worked Example
            </Text>
            <View className="bg-slate-900/90 p-3.5 rounded-2xl border border-slate-700 mb-2">
              <Text className="text-red-300 text-xs line-through mb-1">Before: {lesson.example.before}</Text>
              <Text className="text-emerald-300 text-xs font-semibold">After: {lesson.example.after}</Text>
            </View>
            <Text className="text-slate-400 text-[10px] italic">{lesson.example.explanation}</Text>
          </View>
        )}

        {/* Check Questions */}
        <Text className="text-white font-bold text-base mb-3">Check Questions</Text>
        {lesson.questions.map((q, qIdx) => (
          <View key={qIdx} className="bg-slate-800 p-4 rounded-2xl border border-slate-700 mb-4">
            <Text className="text-slate-200 text-xs font-semibold mb-3">{q.prompt}</Text>
            {q.options.map((opt, optIdx) => {
              const isSelected = answers[`question_${qIdx}`] === String(optIdx);
              return (
                <TouchableOpacity
                  key={optIdx}
                  onPress={() => setAnswers({ ...answers, [`question_${qIdx}`]: String(optIdx) })}
                  className={`p-3 rounded-xl border mb-2 flex-row items-center justify-between ${
                    isSelected
                      ? "bg-indigo-950/70 border-indigo-500"
                      : "bg-slate-900/60 border-slate-700/60"
                  }`}
                >
                  <Text className={`text-xs flex-1 ${isSelected ? "text-white font-bold" : "text-slate-300"}`}>
                    {opt}
                  </Text>
                  {isSelected && <CheckCircle2 size={16} color="#818CF8" />}
                </TouchableOpacity>
              );
            })}
          </View>
        ))}

        {/* Practical Assignment */}
        {lesson.assignment && (
          <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-5">
            <Text className="text-indigo-400 font-bold text-xs uppercase tracking-wider mb-1">
              Assignment: {lesson.assignment.label}
            </Text>
            <Text className="text-slate-200 text-xs leading-relaxed mb-3">{lesson.assignment.prompt}</Text>

            <View className="flex-row justify-between mb-2">
              <Text className="text-slate-400 text-[10px]">Min {minWords} words</Text>
              <Text
                className={`text-[10px] font-bold ${
                  wordCount >= minWords ? "text-emerald-400" : "text-amber-400"
                }`}
              >
                {wordCount} words written
              </Text>
            </View>

            <TextInput
              value={draft}
              onChangeText={setDraft}
              placeholder="Write your response here..."
              placeholderTextColor="#64748B"
              multiline
              className="bg-slate-900 text-white p-3.5 rounded-2xl border border-slate-700 text-xs min-h-[110px] mb-3"
            />

            {/* Checklist items */}
            <Text className="text-slate-400 text-[10px] font-bold uppercase mb-2">Self-Review Checklist:</Text>
            {lesson.assignment.checklist.map((item, idx) => (
              <View key={idx} className="flex-row items-center mb-1.5">
                <Check size={14} color="#34D399" />
                <Text className="text-slate-300 text-xs ml-2">{item}</Text>
              </View>
            ))}

            <TouchableOpacity
              onPress={() => setReviewed(!reviewed)}
              className="flex-row items-center mt-3 pt-3 border-t border-slate-700/60"
            >
              <View
                className={`w-5 h-5 rounded-md border items-center justify-center mr-2 ${
                  reviewed ? "bg-indigo-600 border-indigo-500" : "border-slate-600"
                }`}
              >
                {reviewed && <Check size={12} color="#FFF" />}
              </View>
              <Text className="text-slate-300 text-xs">I have verified my response against the checklist.</Text>
            </TouchableOpacity>
          </View>
        )}

        {/* Submit Button */}
        <TouchableOpacity
          disabled={submitMutation.isPending}
          onPress={() => submitMutation.mutate()}
          className="bg-indigo-600 py-4 rounded-2xl items-center mb-5"
        >
          {submitMutation.isPending ? (
            <ActivityIndicator color="#FFF" />
          ) : (
            <Text className="text-white font-bold text-sm">Check Answers & Save Progress</Text>
          )}
        </TouchableOpacity>

        {/* Submission Feedback */}
        {submissionResult && (
          <View
            className={`p-5 rounded-3xl border mb-6 ${
              submissionResult.completed
                ? "bg-emerald-950/50 border-emerald-500/50"
                : "bg-amber-950/50 border-amber-500/50"
            }`}
          >
            <Text
              className={`font-bold text-base mb-1 ${
                submissionResult.completed ? "text-emerald-300" : "text-amber-300"
              }`}
            >
              {submissionResult.completed ? "Lesson Complete! (+40 XP)" : "Draft Saved"}
            </Text>
            <Text className="text-slate-300 text-xs">
              Correct questions: {submissionResult.correct_count} / {submissionResult.total_questions}.
              {!submissionResult.min_words_met && ` Write at least ${lesson.assignment.min_words} words.`}
              {!reviewed && " Check the self-review confirmation to complete."}
            </Text>
          </View>
        )}

        {/* Next / Previous Lesson Buttons */}
        <View className="flex-row justify-between items-center mb-10">
          {data.previous_lesson ? (
            <TouchableOpacity
              onPress={() =>
                router.replace(`/courses/${courseSlug}/${data.previous_lesson!.slug}` as any)
              }
              className="flex-row items-center bg-slate-800 px-4 py-3 rounded-xl border border-slate-700"
            >
              <ArrowLeft size={16} color="#A5B4FC" />
              <Text className="text-indigo-200 text-xs font-semibold ml-2">Previous</Text>
            </TouchableOpacity>
          ) : (
            <View />
          )}

          {data.next_lesson && (
            <TouchableOpacity
              onPress={() =>
                router.replace(`/courses/${courseSlug}/${data.next_lesson!.slug}` as any)
              }
              className="flex-row items-center bg-indigo-600 px-4 py-3 rounded-xl"
            >
              <Text className="text-white text-xs font-semibold mr-2">Next Lesson</Text>
              <ArrowRight size={16} color="#FFF" />
            </TouchableOpacity>
          )}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
