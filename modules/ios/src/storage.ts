// The little the app remembers on the device between launches (chosen indicators, the agent's command cursor). One seam so
// tests hand the logic a memory instead of the native module.
import AsyncStorage from "@react-native-async-storage/async-storage";

export interface KeyValue {
  get(key: string): Promise<string | null>;
  set(key: string, value: string): Promise<void>;
}

export const deviceStorage: KeyValue = {
  get: (key) => AsyncStorage.getItem(key),
  set: (key, value) => AsyncStorage.setItem(key, value),
};

export function memoryStorage(initial: Record<string, string> = {}): KeyValue {
  const map = new Map(Object.entries(initial));
  return { get: async (key) => map.get(key) ?? null, set: async (key, value) => void map.set(key, value) };
}
