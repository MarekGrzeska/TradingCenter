// What stands in front of the tabs: no configuration, no sign-in, no role.
import { View } from "react-native";
import { Body, Button, Card, Heading, Page } from "../components/ui.tsx";
import { t } from "../strings.ts";

export function SignInScreen({ failed, onSignIn }: { failed: boolean; onSignIn(): void }) {
  return (
    <Page>
      <View style={{ flex: 1, justifyContent: "center", gap: 16 }}>
        <Heading>{t.signIn.title}</Heading>
        <Body muted>{t.signIn.body}</Body>
        {failed ? <Body>{t.signIn.failed}</Body> : null}
        <Button label={t.signIn.button} onPress={onSignIn} />
      </View>
    </Page>
  );
}

export function NoAccessScreen({ name, onSignOut }: { name: string | null; onSignOut(): void }) {
  return (
    <Page>
      <View style={{ flex: 1, justifyContent: "center", gap: 16 }}>
        <Heading>{t.noAccess.title}</Heading>
        <Body muted>{name === null ? t.noAccess.body : `${name}: ${t.noAccess.body}`}</Body>
        <Button label={t.noAccess.out} tone="plain" onPress={onSignOut} />
      </View>
    </Page>
  );
}

export function UnconfiguredScreen({ missing }: { missing: string[] }) {
  return (
    <Page>
      <Heading>{t.unconfigured.title}</Heading>
      <Card>
        <Body muted>{t.unconfigured.body}</Body>
        <Body>{missing.join(", ")}</Body>
      </Card>
    </Page>
  );
}
