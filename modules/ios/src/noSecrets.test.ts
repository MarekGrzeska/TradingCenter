// Spec ios-app, "Aplikacja nie zna klucza": nothing the bundle is built from names a service's secret. The app's only credential is
// the person's own token, got at sign-in.
declare const require: (id: string) => any;
declare const __dirname: string;
const { readdirSync, readFileSync, statSync } = require("node:fs");
const { join } = require("node:path");

const root = join(__dirname, "..");
const files = (dir: string): string[] =>
  readdirSync(dir).flatMap((name: string) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(ts|tsx|mjs)$/.test(name) && !/\.test\.tsx?$|generated\.ts$/.test(name) ? [path] : [];
  });

const FORBIDDEN = /GATEWAY_API_KEY|OPENAI_API_KEY|X-API-Key|sk-[A-Za-z0-9]{20,}|BEGIN (RSA |EC )?PRIVATE KEY/i;

describe("the app's bundle", () => {
  it("names no service key, no model key and no private key anywhere it is built from", () => {
    const sources = [...files(join(root, "src")), ...files(join(root, "app")), ...files(join(root, "chart-island")), join(root, "app.config.ts"), join(root, ".env.example"), join(root, "package.json")];

    const offenders = sources.filter((path) => FORBIDDEN.test(readFileSync(path, "utf8")));

    expect(offenders).toEqual([]);
  });
});
