// The chart: a WebView holding the chart page (chart-island/), with no network of its own. The shell talks to it through a
// `Channel`; the page's reports come back through `onPage`.
import { type ComponentType, forwardRef, type Ref, useEffect, useImperativeHandle, useMemo, useRef } from "react";
import { WebView, type WebViewMessageEvent, type WebViewProps } from "react-native-webview";
import { chartVars } from "../theme.ts";
import { parseFromPage, type FromPage } from "./bridge.ts";
import { createChannel, type Channel } from "./channel.ts";
import { ISLAND_HTML } from "./islandHtml.generated.ts";

// The library's class component does not satisfy this React's JSX element check; the props are its own.
const Web = WebView as unknown as ComponentType<WebViewProps & { ref?: Ref<WebView> }>;

export interface IslandChartHandle {
  channel: Channel;
}

/** Nothing may be opened from inside the page: its own document is the only thing it ever loads. */
const ALLOWED = /^about:blank$/;

export const IslandChart = forwardRef<IslandChartHandle, { onPage?(message: FromPage): void }>(function IslandChart({ onPage }, handle) {
  const web = useRef<WebView>(null);
  const channel = useMemo(() => createChannel((text) => web.current?.postMessage(text)), []);
  useImperativeHandle(handle, () => ({ channel }), [channel]);

  useEffect(() => {
    channel.send({ kind: "theme", vars: chartVars });
  }, [channel]);

  const onMessage = (event: WebViewMessageEvent) => {
    const message = parseFromPage(event.nativeEvent.data);
    if (message === null) return;
    if (message.kind === "ready") channel.ready();
    onPage?.(message);
  };

  return (
    <Web
      ref={web}
      originWhitelist={["about:*"]}
      source={{ html: ISLAND_HTML }}
      onMessage={onMessage}
      onShouldStartLoadWithRequest={(request: { url: string }) => ALLOWED.test(request.url)}
      // The system killed the web content process (memory): the page starts again and is told what it had.
      onContentProcessDidTerminate={() => {
        channel.reset();
        web.current?.reload();
      }}
      javaScriptEnabled
      scrollEnabled={false}
      bounces={false}
      overScrollMode="never"
      contentMode="mobile"
      style={{ flex: 1, backgroundColor: chartVars["--color-panel"] }}
    />
  );
});
