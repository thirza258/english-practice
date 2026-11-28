import * as Notifications from "expo-notifications";
import { Platform } from "react-native";

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

export async function requestNotificationPermissions(): Promise<boolean> {
  const { status: existingStatus } = await Notifications.getPermissionsAsync();
  let finalStatus = existingStatus;

  if (existingStatus !== "granted") {
    const { status } = await Notifications.requestPermissionsAsync();
    finalStatus = status;
  }

  if (finalStatus !== "granted") {
    return false;
  }

  if (Platform.OS === "android") {
    await Notifications.setNotificationChannelAsync("default", {
      name: "default",
      importance: Notifications.AndroidImportance.MAX,
      vibrationPattern: [0, 250, 250, 250],
      lightColor: "#6366F1",
    });
  }

  return true;
}

export async function scheduleDailyPracticeReminder(hour: number = 19, minute: number = 0) {
  await Notifications.cancelAllScheduledNotificationsAsync();

  await Notifications.scheduleNotificationAsync({
    content: {
      title: "English Practice Time 🎯",
      body: "Your 15-minute daily practice is ready. Keep your skills sharp!",
      sound: true,
    },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.DAILY,
      hour,
      minute,
    },
  });
}

export async function scheduleStreakProtectionReminder() {
  await Notifications.scheduleNotificationAsync({
    content: {
      title: "🔥 Keep your streak alive!",
      body: "Don't break your practice streak before midnight UTC. Complete today's challenge!",
      sound: true,
    },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.DAILY,
      hour: 22,
      minute: 0,
    },
  });
}

export async function notifyWordsDueForReview(count: number) {
  if (count <= 0) return;
  await Notifications.scheduleNotificationAsync({
    content: {
      title: "Vocabulary Ready for Review 📚",
      body: `You have ${count} words ready for spaced repetition recall!`,
    },
    trigger: null, // Send immediately
  });
}
