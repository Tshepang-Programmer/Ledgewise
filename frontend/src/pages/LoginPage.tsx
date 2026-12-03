import { useState } from "react";
import { login } from "../api";
import CardLayout from "../components/CardLayout";
import SubmitButton from "../components/SubmitButton";
import TextField from "../components/TextField";
import { useFormSubmit } from "../hooks/useFormSubmit";
import LinkButton from "../components/LinkButton";

type LoginPageProps = {
  onLoggedIn: () => void;
  onSwitch: () => void;
};

export default function LoginPage({ onLoggedIn, onSwitch }: LoginPageProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const { handleSubmit, loading, error } = useFormSubmit(async () => {
    await login(email, password);
    onLoggedIn();
  });

  return (
    <CardLayout
      title="Welcome back"
      description="Sign in to keep your finances in view."
      footer={
        <>
          <LinkButton onClick={onSwitch}>Create an account</LinkButton>
        </>
      }
    >
      <form onSubmit={handleSubmit}>
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />

        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}

        <SubmitButton loading={loading} loadingLabel="Signing in…">
          Log in
        </SubmitButton>
      </form>
    </CardLayout>
  );
}