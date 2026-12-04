// A tab whose group has not been built yet says so plainly, so a build never shows an empty page without a reason.
import { Body, Card, Heading, Page } from "../components/ui.tsx";

export function Soon({ title }: { title: string }) {
  return (
    <Page>
      <Heading>{title}</Heading>
      <Card>
        <Body muted>Ten ekran powstaje w kolejnym etapie.</Body>
      </Card>
    </Page>
  );
}
