//frontend/src/App.tsx
import { Navigate, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import type { ReactElement } from "react";
import CategoriesPage from "./pages/CategoriesPage";

import PaymentPlannerPage from "./pages/PaymentPlannerPage";

import { useAuth } from "./auth/AuthContext";
import AppShell from "./components/AppShell";
import { NAV_ITEMS, SETTINGS_ITEM } from "./nav";
import LoginPage from "./pages/LoginPage";
import PlaceholderPage from "./pages/PlaceholderPage";
import RegisterPage from "./pages/RegisterPage";
import TransactionsPage from "./pages/TransactionsPage";

const PAGES = [...NAV_ITEMS, SETTINGS_ITEM];

// Only logged-in users get past this. Everyone else goes to /login.
function RequireAuth() {
  const { status } = useAuth();
  if (status === "loading") return null;
  return status === "authenticated" ? <Outlet /> : <Navigate to="/login" replace />;
}

// Pages with real content. Everything else still shows the placeholder.
const REAL_PAGES: Record<string, ReactElement> = {
  "/categories": <CategoriesPage />,
  "/transactions": <TransactionsPage />,
  "/payment-planner": <PaymentPlannerPage />,
};

// Only logged-out users get past this. Logged-in users go to the app.
function PublicOnly() {
  const { status } = useAuth();
  if (status === "loading") return null;
  return status === "authenticated" ? <Navigate to="/" replace /> : <Outlet />;
}

function LoginRoute() {
  const { refreshUser } = useAuth();
  const navigate = useNavigate();
  return (
    <LoginPage onLoggedIn={() => void refreshUser()} onSwitch={() => navigate("/register")} />
  );
}

function RegisterRoute() {
  const navigate = useNavigate();
  return (
    <RegisterPage onRegistered={() => navigate("/login")} onSwitch={() => navigate("/login")} />
  );
}

export default function App() {
  return (
    <Routes>
      <Route element={<PublicOnly />}>
        <Route path="/login" element={<LoginRoute />} />
        <Route path="/register" element={<RegisterRoute />} />
      </Route>

      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route index element={<Navigate to="/categories" replace />} />
          {PAGES.map((page) => (
            <Route
              key={page.path}
              path={page.path}
              element={REAL_PAGES[page.path] ?? <PlaceholderPage title={page.label} description={page.description} />}
            />
          ))}
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
