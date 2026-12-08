// The five tabs: Rynek, Konto, Agent, Automatyka (route `signals`, which push links name), Archiwa. A viewer sees only Archiwa; the others are hidden, not disabled.
import { Ionicons } from "@expo/vector-icons";
import { Tabs } from "expo-router";
import { useWindowDimensions } from "react-native";
import { tabsFor, type TabName } from "../../src/access/roles.ts";
import { useApp } from "../../src/app-context.tsx";
import { t } from "../../src/strings.ts";
import { colors } from "../../src/theme.ts";

const TABS: { name: TabName; icon: keyof typeof Ionicons.glyphMap }[] = [
  { name: "market", icon: "stats-chart" },
  { name: "account", icon: "wallet" },
  { name: "agent", icon: "chatbubble-ellipses" },
  { name: "signals", icon: "flash" },
  { name: "archives", icon: "library" },
];

// Set on every screen: a screen's own `tabBarStyle: undefined` would replace a navigator-wide one and leave the theme's white.
const BAR = { backgroundColor: colors.tabBar, borderTopColor: colors.line } as const;

export default function TabsLayout() {
  const allowed = tabsFor(useApp().me.roles);
  const { width, height } = useWindowDimensions();
  // Landscape gives the chart the whole screen: the bar goes, and comes back when the phone is turned up.
  const landscape = width > height;
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.accent,
        tabBarInactiveTintColor: colors.muted,
        tabBarLabelStyle: { fontSize: 11, fontWeight: "600" },
        sceneStyle: { backgroundColor: colors.bg },
      }}
    >
      {TABS.map((tab) => (
        <Tabs.Screen
          key={tab.name}
          name={tab.name}
          options={{
            title: t.tabs[tab.name],
            tabBarAccessibilityLabel: t.tabs[tab.name],
            tabBarStyle: tab.name === "market" && landscape ? { ...BAR, display: "none" } : BAR,
            href: allowed.includes(tab.name) ? undefined : null,
            tabBarIcon: ({ color }) => <Ionicons name={tab.icon} color={String(color)} size={24} />,
          }}
        />
      ))}
    </Tabs>
  );
}
