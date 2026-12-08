/**
 * The document a frame shows: the stored body with a content policy that lets nothing load and links that open a new
 * tab. The frame's own `sandbox` (no scripts, no same origin) is the wall; this is the second one, inside it.
 */

export const PREVIEW_POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:";

/** Without `allow-scripts` and `allow-same-origin`: the body cannot run, and cannot read the terminal or its sign-in. */
export const PREVIEW_SANDBOX = "allow-popups allow-popups-to-escape-sandbox";

const HEAD = `<meta http-equiv="Content-Security-Policy" content="${PREVIEW_POLICY}"><base target="_blank">`;

export function previewDocument(body: string): string {
  // After an existing <head> so a doctype stays first and the page keeps standards mode; before everything otherwise.
  const anchor = /<head(\s[^>]*)?>/i.exec(body) ?? /^\s*<!doctype[^>]*>/i.exec(body);
  if (anchor) {
    const at = anchor.index + anchor[0].length;
    return body.slice(0, at) + HEAD + body.slice(at);
  }
  return HEAD + body;
}
