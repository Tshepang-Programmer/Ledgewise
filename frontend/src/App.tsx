import { useEffect, useState } from "react";

import { clearToken, getMe, getToken, type User } from "./api";
import CardLayout from "./components/CardLayout";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";

type View = "login" | "register";

function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState<boolean>(() => getToken() !== null);
  const [view, setView] = useState<View>("login");

  // On page load, if we have a stored token, find out who it belongs to.
  useEffect(() => {
    if (!getToken()) return;
    getMe()
      .then(setUser)
      .catch(clearToken)
      .finally(() => setChecking(false));
  }, []);

  function handleLoggedIn() {
    getMe().then(setUser).catch(clearToken);
  }

  function handleLogout() {
    clearToken();
    setUser(null);
    setView("login");
  }

  if (checking) {
    return null;
  }

  // Temporary placeholder until the real app shell arrives in Phase 2.
  if (user) {
    return (
      <CardLayout title="You're signed in" description={`Logged in as ${user.email}`}>
        <button className="button" type="button" onClick={handleLogout}>
          Log out
        </button>
      </CardLayout>
    );
  }

  return view === "login" ? (
    <LoginPage onLoggedIn={handleLoggedIn} onSwitch={() => setView("register")} />
  ) : (
    <RegisterPage onRegistered={() => setView("login")} onSwitch={() => setView("login")} />
  );
}

export default App;