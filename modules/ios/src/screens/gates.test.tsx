import { fireEvent, render, screen } from "@testing-library/react-native";
import { NoAccessScreen, SignInScreen, UnconfiguredScreen } from "./gates.tsx";
import { Problem } from "../components/ui.tsx";

describe("gates", () => {
  it("offers sign-in, and says so when the last attempt failed", async () => {
    const onSignIn = jest.fn();
    await render(<SignInScreen failed onSignIn={onSignIn} />);

    expect(screen.getByText(/nie udało/)).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Zaloguj" }));
    expect(onSignIn).toHaveBeenCalled();
  });

  it("names the account that has no role and lets it sign out", async () => {
    const onSignOut = jest.fn();
    await render(<NoAccessScreen name="Jan" onSignOut={onSignOut} />);

    expect(screen.getByText(/Jan/)).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Wyloguj" }));
    expect(onSignOut).toHaveBeenCalled();
  });

  it("lists what a build lacks", async () => {
    await render(<UnconfiguredScreen missing={["clientId", "gatewayUrl"]} />);
    expect(screen.getByText("clientId, gatewayUrl")).toBeTruthy();
  });
});

describe("Problem", () => {
  it("tells a source out of reach from a session that is over, and offers a retry only for the first", async () => {
    const retry = jest.fn();
    const { rerender } = await render(<Problem kind="unreachable" onRetry={retry} />);
    expect(screen.getByText(/niedostępne/)).toBeTruthy();
    await fireEvent.press(screen.getByRole("button", { name: "Spróbuj jeszcze raz" }));
    expect(retry).toHaveBeenCalled();

    await rerender(<Problem kind="session" onRetry={retry} />);
    expect(screen.getByText(/Sesja wygasła/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Spróbuj jeszcze raz" })).toBeNull();
  });
});
