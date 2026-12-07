// frontend/src/components/AccountMenu.tsx
import { useId, useRef, useState } from "react";

import { useAuth } from "../auth/AuthContext";
import { useDismiss, type DismissReason } from "../hooks/useDismiss";
import "./AccountMenu.css";
import Icon from "./Icon";
import ThemeSelector from "./ThemeSelector";

export default function AccountMenu() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelId = useId();

  const email = user?.email ?? "";
  const initial = email.charAt(0).toUpperCase() || "?";

  useDismiss(containerRef, open, (reason: DismissReason) => {
    setOpen(false);
    // Escape: put focus back on the trigger. Outside press: leave focus alone.
    if (reason === "escape") {
      triggerRef.current?.focus();
    }
  });

  return (
    <div className="account-menu" ref={containerRef}>
      <button
        ref={triggerRef}
        className="account-trigger"
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="account-avatar" aria-hidden="true">
          {initial}
        </span>
        <span className="account-email">{email}</span>
        <span className="account-chevron">
          <Icon name="chevronUp" size={16} />
        </span>
      </button>

      {open && (
        <div className="account-panel" id={panelId}>
          <p className="account-panel-email">{email}</p>
          <ThemeSelector />
          <button className="nav-link" type="button" onClick={logout}>
            <Icon name="logout" />
            <span>Log out</span>
          </button>
        </div>
      )}
    </div>
  );
}