//frontend/src/App.tsx
import { Navigate, Outlet, Route, Routes, useNavigate } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import CardLayout from "./components/CardLayout";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";

// Only logged-in users get past this. Everyone else goes to /login.
function RequireAuth() {
  const { status } = useAuth();
  if (status === "loading") return null;
  return status === "authenticated" ? <Outlet /> : <Navigate to="/login" replace />;
}

// Only logged-out users get past this. Logged-in users go to the app.
function PublicOnly() {
  const { status } = useAuth();
  if (status === "loading") return null;
  return status === "authenticated" ? <Navigate to="/" replace /> : <Outlet />;
}

function LoginRoute() {
  const { refreshUser } = useAuth();
  const navigate = useNavigate();
  // Once refreshUser makes us "authenticated", PublicOnly redirects to "/".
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

// Temporary until the real shell is built in the next step.
function SignedInPlaceholder() {
  const { user, logout } = useAuth();
  return (
    <CardLayout title="You're signed in" description={`Logged in as ${user?.email}`}>
      <button className="button" type="button" onClick={logout}>
        Log out
      </button>
    </CardLayout>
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
        <Route path="/" element={<SignedInPlaceholder />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}