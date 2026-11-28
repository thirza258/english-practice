import React, { useEffect } from "react";
import { Stack, useRouter, useSegments } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { View, ActivityIndicator } from "react-native";
import { useAuthStore } from "../store/useAuthStore";
import "../global.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 2,
      staleTime: 1000 * 60 * 5, // 5 minutes cache
    },
  },
});

function RootNavigation() {
  const { isOnboarded, isLoading, initialize } = useAuthStore();
  const segments = useSegments();
  const router = useRouter();

  useEffect(() => {
    initialize();
  }, []);

  useEffect(() => {
    if (isLoading) return;

    const inOnboarding = segments[0] === "onboarding";
    if (!isOnboarded && !inOnboarding) {
      router.replace("/onboarding");
    } else if (isOnboarded && inOnboarding) {
      router.replace("/(tabs)");
    }
  }, [isOnboarded, isLoading, segments]);

  if (isLoading) {
    return (
      <View className="flex-1 bg-slate-900 items-center justify-center">
        <ActivityIndicator size="large" color="#6366F1" />
      </View>
    );
  }

  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: "#0F172A" },
      }}
    >
      <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      <Stack.Screen name="onboarding" options={{ headerShown: false }} />
      <Stack.Screen
        name="exercises/speaking"
        options={{
          presentation: "modal",
          headerShown: true,
          headerTitle: "Speaking Practice",
          headerTintColor: "#FFF",
          headerStyle: { backgroundColor: "#1E293B" },
        }}
      />
      <Stack.Screen
        name="exercises/listening"
        options={{
          presentation: "modal",
          headerShown: true,
          headerTitle: "Listening Practice",
          headerTintColor: "#FFF",
          headerStyle: { backgroundColor: "#1E293B" },
        }}
      />
      <Stack.Screen
        name="exercises/vocabulary"
        options={{
          presentation: "modal",
          headerShown: true,
          headerTitle: "Spaced Repetition (SRS)",
          headerTintColor: "#FFF",
          headerStyle: { backgroundColor: "#1E293B" },
        }}
      />
      <Stack.Screen
        name="exercises/grammar"
        options={{
          presentation: "modal",
          headerShown: true,
          headerTitle: "Grammar Mastery",
          headerTintColor: "#FFF",
          headerStyle: { backgroundColor: "#1E293B" },
        }}
      />
      <Stack.Screen
        name="exercises/writing"
        options={{
          presentation: "modal",
          headerShown: true,
          headerTitle: "IELTS Writing",
          headerTintColor: "#FFF",
          headerStyle: { backgroundColor: "#1E293B" },
        }}
      />
      <Stack.Screen
        name="courses/[courseSlug]/[lessonSlug]"
        options={{
          headerShown: true,
          headerTitle: "Lesson",
          headerTintColor: "#FFF",
          headerStyle: { backgroundColor: "#1E293B" },
        }}
      />
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <QueryClientProvider client={queryClient}>
        <StatusBar style="light" />
        <RootNavigation />
      </QueryClientProvider>
    </SafeAreaProvider>
  );
}
