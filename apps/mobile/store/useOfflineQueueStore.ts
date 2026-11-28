import { create } from "zustand";
import type { SyncAction } from "@english-practice/types";
import { syncOfflineActions } from "@english-practice/api-client";
import { useAuthStore } from "./useAuthStore";

interface OfflineQueueState {
  queue: SyncAction[];
  isSyncing: boolean;
  addAction: (action: SyncAction) => void;
  removeAction: (id: string) => void;
  clearQueue: () => void;
  processQueue: (deviceId: string) => Promise<boolean>;
}

export const useOfflineQueueStore = create<OfflineQueueState>((set, get) => ({
  queue: [],
  isSyncing: false,

  addAction: (action: SyncAction) => {
    set((state) => ({
      queue: [...state.queue, action],
    }));
  },

  removeAction: (id: string) => {
    set((state) => ({
      queue: state.queue.filter((a) => a.id !== id),
    }));
  },

  clearQueue: () => set({ queue: [] }),

  processQueue: async (deviceId: string) => {
    const { queue, isSyncing } = get();
    if (isSyncing || queue.length === 0) return true;

    set({ isSyncing: true });
    try {
      const resp = await syncOfflineActions(deviceId, queue);
      if (resp.ok) {
        set({ queue: [] });
        if (resp.profile) {
          useAuthStore.getState().setProfile(resp.profile);
        }
        if (resp.learning) {
          useAuthStore.getState().setRewards(resp.learning);
        }
        return true;
      }
      return false;
    } catch (err) {
      console.warn("Offline sync failed; remaining in offline queue.", err);
      return false;
    } finally {
      set({ isSyncing: false });
    }
  },
}));
