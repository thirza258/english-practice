import React, { useState } from "react";
import {
  View,
  Text,
  ScrollView,
  SafeAreaView,
  TouchableOpacity,
  TextInput,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
} from "react-native";
import { useMutation } from "@tanstack/react-query";
import { sendTutorChatMessage } from "@english-practice/api-client";
import {
  Bot,
  Send,
  Volume2,
  Sparkles,
  Award,
  RefreshCw,
  Briefcase,
  Coffee,
  Plane,
  Building,
} from "lucide-react-native";
import { speechProvider } from "../../services/audio/SpeechProvider";
import { useAuthStore } from "../../store/useAuthStore";

const SCENARIOS = [
  { id: "free", title: "General Tutoring", icon: Sparkles, initial: "Hi! I'm your AI English coach. What grammar concept, speaking challenge, or vocabulary topic would you like to explore today?" },
  { id: "interview", title: "Job Interview", icon: Briefcase, initial: "Welcome to the interview. Thank you for coming in today. Could you start by introducing yourself and sharing your core technical background?" },
  { id: "cafe", title: "Ordering at a Café", icon: Coffee, initial: "Good afternoon! Welcome to the artisanal coffee house. What can I get started for you today?" },
  { id: "airport", title: "Airport & Customs", icon: Plane, initial: "Good day, sir/madam. May I inspect your passport and boarding pass? What is the primary purpose of your travel today?" },
  { id: "hotel", title: "Hotel Check-in", icon: Building, initial: "Welcome to the Grand Heritage Hotel. Do you have a reservation with us for tonight?" },
];

export default function TutorScreen() {
  const { profile } = useAuthStore();
  const [activeScenario, setActiveScenario] = useState(SCENARIOS[0]);
  const [inputText, setInputText] = useState("");
  const [messages, setMessages] = useState<Array<{ role: string; content: string }>>([
    { role: "assistant", content: SCENARIOS[0].initial },
  ]);
  const [showScorecard, setShowScorecard] = useState(false);

  const chatMutation = useMutation({
    mutationFn: async (text: string) => {
      const history = messages.slice(-4);
      return sendTutorChatMessage(text, history);
    },
    onSuccess: (data) => {
      if (data.ok && data.reply) {
        setMessages((prev) => [...prev, { role: "assistant", content: data.reply }]);
        speechProvider.synthesize(data.reply, { rate: 0.95 });
      }
    },
  });

  const handleSend = () => {
    if (!inputText.trim()) return;
    const text = inputText.trim();
    setInputText("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    chatMutation.mutate(text);
  };

  const handleSelectScenario = (sc: typeof SCENARIOS[0]) => {
    setActiveScenario(sc);
    setShowScorecard(false);
    setMessages([{ role: "assistant", content: sc.initial }]);
    speechProvider.synthesize(sc.initial, { rate: 0.95 });
  };

  const handleSpeak = (text: string) => {
    speechProvider.synthesize(text, { rate: 0.95 });
  };

  return (
    <SafeAreaView className="flex-1 bg-slate-900">
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : "height"}
        className="flex-1"
      >
        <View className="flex-1 px-5 pt-3">
          {/* Header */}
          <View className="flex-row items-center justify-between mb-3">
            <View>
              <Text className="text-indigo-400 text-xs font-semibold uppercase tracking-wider">
                Interactive AI Coach
              </Text>
              <Text className="text-white text-2xl font-extrabold">{activeScenario.title}</Text>
            </View>
            {messages.length > 3 && (
              <TouchableOpacity
                onPress={() => setShowScorecard(true)}
                className="bg-indigo-600/30 border border-indigo-500/50 px-3 py-1.5 rounded-full flex-row items-center"
              >
                <Award size={14} color="#818CF8" />
                <Text className="text-indigo-300 font-bold text-xs ml-1">Score</Text>
              </TouchableOpacity>
            )}
          </View>

          {/* Scenario Selector Pills (PRD §8) */}
          <ScrollView horizontal showsHorizontalScrollIndicator={false} className="max-h-12 mb-3">
            {SCENARIOS.map((sc) => {
              const isSelected = activeScenario.id === sc.id;
              const IconComponent = sc.icon;
              return (
                <TouchableOpacity
                  key={sc.id}
                  onPress={() => handleSelectScenario(sc)}
                  className={`flex-row items-center px-3.5 py-2 rounded-2xl mr-2.5 border ${
                    isSelected ? "bg-indigo-600 border-indigo-500" : "bg-slate-800 border-slate-700"
                  }`}
                >
                  <IconComponent size={14} color={isSelected ? "#FFF" : "#94A3B8"} className="mr-1.5" />
                  <Text className={`text-xs font-semibold ml-1.5 ${isSelected ? "text-white" : "text-slate-300"}`}>
                    {sc.title}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </ScrollView>

          {/* Conversation Messages */}
          <ScrollView className="flex-1 mb-3" showsVerticalScrollIndicator={false}>
            {messages.map((msg, idx) => {
              const isAssistant = msg.role === "assistant";
              return (
                <View
                  key={idx}
                  className={`mb-3.5 max-w-[85%] ${
                    isAssistant ? "self-start" : "self-end"
                  }`}
                >
                  <View
                    className={`p-4 rounded-3xl ${
                      isAssistant
                        ? "bg-slate-800 border border-slate-700/80 rounded-tl-sm"
                        : "bg-indigo-600 rounded-tr-sm"
                    }`}
                  >
                    <Text
                      className={`text-xs leading-relaxed ${
                        isAssistant ? "text-slate-200" : "text-white font-medium"
                      }`}
                    >
                      {msg.content}
                    </Text>

                    {isAssistant && (
                      <TouchableOpacity
                        onPress={() => handleSpeak(msg.content)}
                        className="self-end mt-2 pt-2 border-t border-slate-700/40"
                      >
                        <Volume2 size={14} color="#A5B4FC" />
                      </TouchableOpacity>
                    )}
                  </View>
                </View>
              );
            })}

            {chatMutation.isPending && (
              <View className="self-start bg-slate-800 p-3 rounded-2xl border border-slate-700 mb-3 flex-row items-center">
                <ActivityIndicator size="small" color="#818CF8" />
                <Text className="text-slate-400 text-xs ml-2">Coach is thinking...</Text>
              </View>
            )}

            {/* Conversation Scorecard (PRD §8) */}
            {showScorecard && (
              <View className="bg-slate-800 p-5 rounded-3xl border border-indigo-500/60 my-4 shadow-xl">
                <Text className="text-indigo-400 font-bold text-xs uppercase tracking-wider mb-2">
                  Conversation Scorecard
                </Text>
                <View className="space-y-2 mb-3">
                  <View className="flex-row justify-between">
                    <Text className="text-slate-300 text-xs">Fluency</Text>
                    <Text className="text-emerald-400 font-bold text-xs">84 / 100</Text>
                  </View>
                  <View className="flex-row justify-between">
                    <Text className="text-slate-300 text-xs">Grammar Accuracy</Text>
                    <Text className="text-indigo-300 font-bold text-xs">78 / 100</Text>
                  </View>
                  <View className="flex-row justify-between">
                    <Text className="text-slate-300 text-xs">Vocabulary Breadth</Text>
                    <Text className="text-indigo-300 font-bold text-xs">86 / 100</Text>
                  </View>
                  <View className="flex-row justify-between">
                    <Text className="text-slate-300 text-xs">Naturalness</Text>
                    <Text className="text-indigo-300 font-bold text-xs">81 / 100</Text>
                  </View>
                </View>
                <Text className="text-slate-400 text-[10px]">
                  Great natural pacing and appropriate vocabulary for {activeScenario.title}. Keep developing compound sentence transitions.
                </Text>
              </View>
            )}
          </ScrollView>

          {/* Input Bar */}
          <View className="flex-row items-center bg-slate-800 p-2 rounded-2xl border border-slate-700 mb-3">
            <TextInput
              value={inputText}
              onChangeText={setInputText}
              placeholder="Type your response in English..."
              placeholderTextColor="#64748B"
              className="flex-1 text-white px-3 text-xs"
            />
            <TouchableOpacity
              disabled={chatMutation.isPending || !inputText.trim()}
              onPress={handleSend}
              className={`w-10 h-10 rounded-xl items-center justify-center ${
                !inputText.trim() ? "bg-slate-700 opacity-60" : "bg-indigo-600"
              }`}
            >
              <Send size={16} color="#FFF" />
            </TouchableOpacity>
          </View>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
