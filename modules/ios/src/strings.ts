// The interface's words, in Polish like the terminal's. One place, so a screen never carries a literal a test cannot find.
export const t = {
  tabs: { market: "Rynek", account: "Konto", agent: "Agent", signals: "Sygnały", archives: "Archiwa" },
  signIn: { title: "TradingCenter", body: "Zaloguj się kontem Microsoft, żeby zobaczyć rynek i konta.", button: "Zaloguj", failed: "Logowanie się nie udało. Spróbuj jeszcze raz." },
  noAccess: { title: "Brak dostępu", body: "To konto nie ma roli w TradingCenter. Poproś administratora o dostęp.", out: "Wyloguj" },
  unconfigured: { title: "Aplikacja bez konfiguracji", body: "Ten build nie zna adresów usług i rejestracji Entra. Brakuje:" },
  source: {
    session: "Sesja wygasła — zaloguj się ponownie.",
    unreachable: "Źródło niedostępne — dane mogą być nieaktualne.",
    refused: "Źródło odmówiło.",
    unknown: "Coś poszło nie tak.",
  },
  offline: { cached: (time: string) => `Brak sieci — dane z ${time}`, write: "Brak sieci — tej akcji nie da się teraz wykonać." },
  retry: "Spróbuj jeszcze raz",
  loading: "Wczytuję…",
  market: { connecting: "łączę…", connected: "na żywo", reconnecting: "łączę ponownie…", closed: "wstrzymany" },
} as const;
