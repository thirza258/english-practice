import React, { useState } from "react";
import { View, Text, ScrollView, SafeAreaView, TouchableOpacity, Switch, Alert } from "react-native";
import { useRouter } from "expo-router";
import { useAuthStore } from "../../store/useAuthStore";
import { User, Bell, Volume2, Shield, LogOut, RotateCcw, Check, Sparkles } from "lucide-react-native";

export default function ProfileScreen() {
  const router = useRouter();
  const { profile, logout } = useAuthStore();

  const [notificationsEnabled, setNotificationsEnabled] = useState(true);
  const [streakReminders, setStreakReminders] = useState(true);
  const [playbackSpeed, setPlaybackSpeed] = useState<number>(1.0);

  const handleLogout = () => {
    Alert.alert("Log Out", "Are you sure you want to log out of your session?", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Log Out",
        style: "destructive",
        onPress: async () => {
          await logout();
          router.replace("/onboarding");
        },
      },
    ]);
  };

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <ScrollView className="flex-1 px-5 pt-3" showsVerticalScrollIndicator={false}>
        <View className="mb-5">
          <Text className="text-slate-400 text-xs font-semibold uppercase tracking-wider">Account & Preferences</Text>
          <Text className="text-white text-2xl font-extrabold">Profile</Text>
        </View>

        {/* User Card */}
        <View className="bg-slate-800 p-5 rounded-3xl border border-slate-700 mb-5 flex-row items-center">
          <View className="w-14 h-14 rounded-full bg-indigo-600/30 border border-indigo-500 items-center justify-center mr-4">
            <User size={28} color="#818CF8" />
          </View>
          <View className="flex-1">
            <Text className="text-white font-bold text-base">English Learner</Text>
            <Text className="text-slate-400 text-xs mt-0.5">CEFR {profile?.cefr_level || "B2"} • Target 7.5 Band</Text>
          </View>
        </View>

        {/* Audio & Practice Preferences */}
        <Text className="text-white font-bold text-base mb-3">Audio & Speech Speed</Text>
        <View className="bg-slate-800 p-4 rounded-3xl border border-slate-700 mb-5">
          <View className="flex-row items-center mb-3">
            <Volume2 size={18} color="#818CF8" className="mr-2" />
            <Text className="text-white font-semibold text-sm ml-2">Listening Playback Speed</Text>
          </View>

          <View className="flex-row justify-between">
            {[0.75, 1.0, 1.25, 1.5].map((speed) => {
              const isSelected = playbackSpeed === speed;
              return (
                <TouchableOpacity
                  key={speed}
                  onPress={() => setPlaybackSpeed(speed)}
                  className={`px-4 py-2.5 rounded-xl border ${
                    isSelected ? "bg-indigo-600 border-indigo-500" : "bg-slate-900 border-slate-700"
                  }`}
                >
                  <Text className={`text-xs font-bold ${isSelected ? "text-white" : "text-slate-400"}`}>
                    {speed}x
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>
        </View>

        {/* Notifications & Reminders (PRD §19) */}
        <Text className="text-white font-bold text-base mb-3">Reminders & Notifications</Text>
        <View className="bg-slate-800 p-4 rounded-3xl border border-slate-700 mb-5">
          <View className="flex-row items-center justify-between py-2 border-b border-slate-700/60">
            <View className="flex-1 pr-3">
              <Text className="text-white font-medium text-sm">Daily Practice Reminders</Text>
              <Text className="text-slate-400 text-xs mt-0.5">Alerts when your 10-minute session is ready</Text>
            </View>
            <Switch
              value={notificationsEnabled}
              onValueChange={setNotificationsEnabled}
              trackColor={{ false: "#334155", true: "#6366F1" }}
            />
          </View>

          <View className="flex-row items-center justify-between py-2 pt-3">
            <View className="flex-1 pr-3">
              <Text className="text-white font-medium text-sm">Streak Protection Alerts</Text>
              <Text className="text-slate-400 text-xs mt-0.5">Evening reminder before midnight UTC reset</Text>
            </View>
            <Switch
              value={streakReminders}
              onValueChange={setStreakReminders}
              trackColor={{ false: "#334155", true: "#6366F1" }}
            />
          </View>
        </View>

        {/* Security & Token Storage (PRD §17) */}
        <View className="bg-slate-800/60 p-4 rounded-2xl border border-slate-700/60 mb-5">
          <View className="flex-row items-center mb-1">
            <Shield size={16} color="#34D399" />
            <Text className="text-emerald-400 font-bold text-xs uppercase tracking-wider ml-2">
              Expo SecureStore Active
            </Text>
          </View>
          <Text className="text-slate-400 text-xs">
            Session credentials are cryptographically protected in hardware keychain storage. No tokens are written to AsyncStorage.
          </Text>
        </View>

        {/* Actions */}
        <TouchableOpacity
          onPress={handleLogout}
          className="bg-red-950/40 border border-red-500/40 p-4 rounded-2xl flex-row items-center justify-center mb-10"
        >
          <LogOut size={18} color="#F87171" />
          <Text className="text-red-400 font-bold text-sm ml-2">Log Out</Text>
        </TouchableOpacity>
      </ScrollView>
    </SafeAreaView>
  );
}
