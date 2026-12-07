//frontend/src/components/AppShell.tsx
import { useEffect, useRef, useState } from "react";
import { Outlet } from "react-router-dom";

import "./AppShell.css";
import Icon from "./Icon";
import Logo from "./Logo";
import Sidebar from "./Sidebar";

export default function AppShell() {
  const drawerRef = useRef<HTMLDialogElement>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Keep the <dialog> in step with our state.
  useEffect(() => {
    const dialog = drawerRef.current;
    if (!dialog) return;
    if (drawerOpen && !dialog.open) dialog.showModal();
    if (!drawerOpen && dialog.open) dialog.close();
  }, [drawerOpen]);

  // If the window is widened past the mobile layout, close the drawer.
  useEffect(() => {
    const query = window.matchMedia("(min-width: 861px)");
    function handleChange(event: MediaQueryListEvent) {
      if (event.matches) setDrawerOpen(false);
    }
    query.addEventListener("change", handleChange);
    return () => query.removeEventListener("change", handleChange);
  }, []);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>

      <header className="app-topbar">
        <button
          className="topbar-button"
          type="button"
          aria-label="Open navigation"
          aria-haspopup="dialog"
          aria-expanded={drawerOpen}
          onClick={() => setDrawerOpen(true)}
        >
          <Icon name="menu" size={20} />
        </button>
        <Logo />
      </header>

      <div className="app-nav-desktop">
        <Sidebar />
      </div>

      <dialog
        ref={drawerRef}
        className="drawer"
        aria-label="Navigation"
        onClose={() => setDrawerOpen(false)}
        onClick={(event) => {
          // A click on the dimmed backdrop lands on the dialog element itself.
          if (event.target === event.currentTarget) setDrawerOpen(false);
        }}
      >
        <Sidebar onNavigate={() => setDrawerOpen(false)} onClose={() => setDrawerOpen(false)} />
      </dialog>

      <main className="app-main" id="main" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}