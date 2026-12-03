import type { ReactNode } from "react";

import "./ThemeSelector.css";
import { useTheme, type ThemePreference } from "../theme/theme";

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

const ICONS: Record<ThemePreference, ReactNode> = {
  light: (
    <Icon>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </Icon>
  ),
  dark: (
    <Icon>
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </Icon>
  ),
  system: (
    <Icon>
      <rect x="3" y="4" width="18" height="12" rx="2" />
      <path d="M8 20h8M12 16v4" />
    </Icon>
  ),
};

const LABELS: Record<ThemePreference, string> = {
  light: "Light",
  dark: "Dark",
  system: "System",
};

const ORDER: ThemePreference[] = ["light", "dark", "system"];

export default function ThemeSelector() {
  const { preference, setPreference } = useTheme();

  const next = ORDER[(ORDER.indexOf(preference) + 1) % ORDER.length];
  const description = `Appearance: ${LABELS[preference]}. Switch to ${LABELS[next]}.`;

  return (
    <div className="theme-toggle">
      <span className="theme-toggle-label" aria-hidden="true">
        Appearance
      </span>
      <button
        className="theme-toggle-button"
        type="button"
        onClick={() => setPreference(next)}
        title={description}
        aria-label={description}
      >
        {ICONS[preference]}
      </button>
    </div>
  );
}