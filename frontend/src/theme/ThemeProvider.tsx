import { useLayoutEffect, useState, type ReactNode } from "react";

import {
  DARK_QUERY,
  ThemeContext,
  applyTheme,
  readPreference,
  savePreference,
  type ThemePreference,
} from "./theme";

export default function ThemeProvider({ children }: { children: ReactNode }) {
  const [preference, setPreferenceState] =
    useState<ThemePreference>(readPreference);

  // Apply before the browser paints, so there is no flash of the wrong theme.
  useLayoutEffect(() => {
    applyTheme(preference);

    // Follow the operating system live, but only while "system" is selected.
    if (preference !== "system") return;

    const media = window.matchMedia(DARK_QUERY);
    const onChange = () => applyTheme("system");
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [preference]);

  function setPreference(next: ThemePreference) {
    savePreference(next);
    setPreferenceState(next);
  }

  return (
    <ThemeContext.Provider value={{ preference, setPreference }}>
      {children}
    </ThemeContext.Provider>
  );
}