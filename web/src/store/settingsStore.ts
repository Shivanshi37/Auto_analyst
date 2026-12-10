/**
 * settingsStore.ts
 *
 * Persisted user settings.
 */

import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import { DEFAULT_SETTINGS, type Settings } from '@/types/settings'
import { coerceMode } from '@/config/verificationModes'
import { StorageKeys } from '@/utils/storage'

interface SettingsState extends Settings {
  update: <K extends keyof Settings>(key: K, value: Settings[K]) => void
  patch: (values: Partial<Settings>) => void
  reset: () => void
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      ...DEFAULT_SETTINGS,

      update: (key, value) => set({ [key]: value } as Partial<Settings>),

      patch: (values) => set(values),

      // Reads the previous value from the `set` callback rather than
      // from useSettingsStore.getState(): referencing the store inside
      // its own initializer makes its type circular.
      reset: () =>
        set((state) => ({
          ...DEFAULT_SETTINGS,
          // Clearing the API key on a settings reset would be hostile;
          // it is a credential, not a preference.
          apiKey: state.apiKey,
        })),
    }),
    {
      name: StorageKeys.settings,
      storage: createJSONStorage(() => localStorage),
      version: 1,
      /**
       * Merge persisted values over defaults so that settings added in
       * a later release are present for existing users.
       *
       * verificationMode is re-validated on the way in: a value stored
       * by an earlier build (or one the input guard no longer accepts)
       * would otherwise make every request fail with a 400.
       */
      merge: (persisted, current) => {
        const stored = (persisted ?? {}) as Partial<SettingsState>
        return {
          ...current,
          ...stored,
          verificationMode: coerceMode(stored.verificationMode),
        }
      },
    },
  ),
)

/** Non-reactive read, for use inside event handlers and services. */
export const getSettings = (): Settings => useSettingsStore.getState()
