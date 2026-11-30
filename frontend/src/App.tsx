// frontend/src/App.tsx
import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

function App() {
  const [status, setStatus] = useState<string>("loading...");

  useEffect(() => {
    fetch(`${API_URL}/health`)
      .then((res) => res.json())
      .then((data: { status: string }) => setStatus(data.status))
      .catch(() => setStatus("API unreachable"));
  }, []);

  return (
    <main>
      <h1>Ledgewise</h1>
      <p>API status: {status}</p>
    </main>
  );
}

export default App;