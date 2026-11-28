import { create } from "zustand";
import type { LearnerProfileReport, LearningRewardsSummary, OnboardingData } from "@english-practice/types";
import {
  createMobileSession,
  getLearnerProfile,
  refreshSessionToken,
} from "@english-practice/api-client";
import {
  saveAuthTokens,
  getAuthTokens,
  clearAuthTokens,
  initializeApiAuth,
} from "../services/storage/secureStore";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  sessionKey: string | null;
  profile: LearnerProfileReport | null;
  rewards: LearningRewardsSummary | null;
  isLoading: boolean;
  isOnboarded: boolean;

  initialize: () => Promise<void>;
  completeOnboarding: (data: OnboardingData) => Promise<void>;
  refreshTokens: () => Promise<boolean>;
  setProfile: (profile: LearnerProfileReport) => void;
  setRewards: (rewards: LearningRewardsSummary) => void;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: null,
  refreshToken: null,
  sessionKey: null,
  profile: null,
  rewards: null,
  isLoading: true,
  isOnboarded: false,

  initialize: async () => {
    initializeApiAuth();
    try {
      const stored = await getAuthTokens();
      if (stored?.accessToken) {
        set({
          accessToken: stored.accessToken,
          refreshToken: stored.refreshToken,
          sessionKey: stored.sessionKey,
          isOnboarded: true,
        });

        // Load fresh profile from backend
        try {
          const resp = await getLearnerProfile();
          if (resp.ok && resp.profile) {
            set({ profile: resp.profile });
          }
        } catch (fetchErr) {
          console.warn("Could not fetch remote profile; offline or token expired.");
        }
      } else {
        set({ isOnboarded: false });
      }
    } catch (err) {
      console.error("Auth initialization failed:", err);
    } finally {
      set({ isLoading: false });
    }
  },

  completeOnboarding: async (data: OnboardingData) => {
    set({ isLoading: true });
    try {
      const resp = await createMobileSession({ onboarding_data: data });
      if (resp.ok) {
        await saveAuthTokens({
          accessToken: resp.access_token,
          refreshToken: resp.refresh_token,
          sessionKey: resp.session_key,
        });

        set({
          accessToken: resp.access_token,
          refreshToken: resp.refresh_token,
          sessionKey: resp.session_key,
          profile: resp.profile,
          rewards: resp.learning,
          isOnboarded: true,
        });
      }
    } catch (err) {
      console.error("Failed to complete mobile onboarding:", err);
      throw err;
    } finally {
      set({ isLoading: false });
    }
  },

  refreshTokens: async () => {
    const { refreshToken } = get();
    if (!refreshToken) return false;
    try {
      const resp = await refreshSessionToken(refreshToken);
      if (resp.ok) {
        await saveAuthTokens({
          accessToken: resp.access_token,
          refreshToken: resp.refresh_token,
          sessionKey: resp.access_token,
        });
        set({
          accessToken: resp.access_token,
          refreshToken: resp.refresh_token,
          sessionKey: resp.access_token,
        });
        return true;
      }
      return false;
    } catch (err) {
      console.error("Token refresh failed:", err);
      return false;
    }
  },

  setProfile: (profile) => set({ profile }),
  setRewards: (rewards) => set({ rewards }),

  logout: async () => {
    await clearAuthTokens();
    set({
      accessToken: null,
      refreshToken: null,
      sessionKey: null,
      profile: null,
      rewards: null,
      isOnboarded: false,
    });
  },
}));
