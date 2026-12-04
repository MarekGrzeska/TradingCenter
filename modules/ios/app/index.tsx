import { Redirect } from "expo-router";
import { tabsFor } from "../src/access/roles.ts";
import { useApp } from "../src/app-context.tsx";

/** The first tab the role allows. */
export default function Index() {
  const first = tabsFor(useApp().me.roles)[0] ?? "archives";
  return <Redirect href={`/(tabs)/${first}`} />;
}
