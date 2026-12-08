// An artifact's HTML as the phone shows it: JavaScript is off in the WebView, and this policy keeps the page from reaching
// the network for anything — styles and pictures come inline or not at all. A link leaves for Safari, never in the preview.
import { Linking } from "react-native";

export const PREVIEW_POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:";

const META = `<meta http-equiv="Content-Security-Policy" content="${PREVIEW_POLICY}"><meta name="viewport" content="width=device-width, initial-scale=1">`;

/** The body with the policy placed before anything it could govern: after `<head>`, else after the doctype, else first. */
export function previewDocument(body: string): string {
  const head = /<head(\s[^>]*)?>/i.exec(body);
  if (head !== null) return body.slice(0, head.index + head[0].length) + META + body.slice(head.index + head[0].length);
  const doctype = /^\s*<!doctype[^>]*>/i.exec(body);
  if (doctype !== null) return doctype[0] + META + body.slice(doctype[0].length);
  return META + body;
}

const LEAVES = /^(https?:|mailto:)/i;

/** Whether the preview may load `url`: only its own document. A tapped web or mail link goes to the system instead. */
export function previewMayLoad(url: string, open: (url: string) => unknown = Linking.openURL): boolean {
  if (url.startsWith("about:")) return true;
  if (LEAVES.test(url)) void Promise.resolve(open(url)).catch(() => undefined);
  return false;
}
