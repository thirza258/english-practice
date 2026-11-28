import * as SecureStore from "expo-secure-store";
import { configureApiClient } from "@english-practice/api-client";

const AUTH_TOKENS_KEY = "ep_secure_auth_tokens_v1";

export interface StoredTokens {
  accessToken: string;
  refreshToken: string;
  sessionKey: string;
}

export async function saveAuthTokens(tokens: StoredTokens): Promise<void> {
  try {
    await SecureStore.setItemAsync(AUTH_TOKENS_KEY, JSON.stringify(tokens));
  } catch (error) {
    console.error("Failed to save tokens in SecureStore:", error);
  }
}

export async function getAuthTokens(): Promise<StoredTokens | null> {
  try {
    const raw = await SecureStore.getItemAsync(AUTH_TOKENS_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as StoredTokens;
  } catch (error) {
    console.error("Failed to retrieve tokens from SecureStore:", error);
    return null;
  }
}

export async function clearAuthTokens(): Promise<void> {
  try {
    await SecureStore.deleteItemAsync(AUTH_TOKENS_KEY);
  } catch (error) {
    console.error("Failed to clear tokens from SecureStore:", error);
  }
}

// Wire SecureStore token into the shared API client
export function initializeApiAuth() {
  configureApiClient({
    baseUrl: "http://localhost:5170",
    getToken: async () => {
      const tokens = await getAuthTokens();
      return tokens?.accessToken || null;
    },
    onUnauthorized: async () => {
      console.warn("Session unauthorized. Clearing stored auth tokens.");
      await clearAuthTokens();
    },
  });
}
