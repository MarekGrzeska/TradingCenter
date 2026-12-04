// The token store in the iOS Keychain (expo-secure-store), readable only while the phone is unlocked and never carried to
// another device or a backup restored elsewhere.
import * as SecureStore from "expo-secure-store";
import type { Tokens, TokenStore } from "./session.ts";

const KEY = "tradingcenter.tokens";
const OPTIONS: SecureStore.SecureStoreOptions = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

export const keychainStore: TokenStore = {
  async read() {
    const text = await SecureStore.getItemAsync(KEY, OPTIONS);
    if (text === null) return null;
    try {
      const tokens = JSON.parse(text) as Tokens;
      return typeof tokens.refreshToken === "string" && typeof tokens.access === "object" ? tokens : null;
    } catch {
      return null;
    }
  },
  async write(tokens) {
    await SecureStore.setItemAsync(KEY, JSON.stringify(tokens), OPTIONS);
  },
  async clear() {
    await SecureStore.deleteItemAsync(KEY, OPTIONS);
  },
};
