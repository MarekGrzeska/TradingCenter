import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import { AccessGate } from "./access/AccessGate";
import { App } from "./App";
import { startSignInIfNeeded } from "./auth/autoSignIn";
import { answerSilentRenewal } from "./auth/entra";
import { identity, initializeIdentity } from "./data/marketData";

const container = document.getElementById("root");
if (!container) {
  throw new Error("#root element is missing from index.html");
}

/**
 * Sign-in is resolved before the app mounts: the answer comes back in the URL and only MSAL can read it, while a token
 * asked for mid-redirect belongs to nobody and is refused. In local mode there is no session to resolve.
 */
async function start(): Promise<void> {
  if (await answerSilentRenewal()) return;

  // A failure here renders signed-out rather than nothing: that is a state the terminal
  // can say out loud and recover from, and a blank page is neither.
  await initializeIdentity().catch((cause: unknown) => {
    console.error("could not resolve the sign-in state", cause);
  });

  // Before mounting, not from inside a view: a mounted terminal subscribes, is refused,
  // and flashes an error on the way to a sign-in page it was always going to.
  if (startSignInIfNeeded(identity)) return;

  createRoot(container!).render(
    <StrictMode>
      <AccessGate>
        <App />
      </AccessGate>
    </StrictMode>,
  );
}

void start();
