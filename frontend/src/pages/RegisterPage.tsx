import { useState } from "react";

import { register } from "../api";
import CardLayout from "../components/CardLayout";
import SubmitButton from "../components/SubmitButton";
import TextField from "../components/TextField";
import { FormError, useFormSubmit } from "../hooks/useFormSubmit";
import LinkButton from "../components/LinkButton";


type RegisterPageProps = {
  onRegistered: () => void;
  onSwitch: () => void;
};

export default function RegisterPage({
  onRegistered,
  onSwitch,
}: RegisterPageProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const { handleSubmit, loading, error } = useFormSubmit(async () => {
    if (password.length < 8) {
      throw new FormError("Choose a password with at least 8 characters.");
    }
    await register(email, password);
    onRegistered();
  });

  return (
    <CardLayout
      title="Create your account"
      description="Track your income, investments, expenses, and see where YOUR money goes"
      footer={
        <>
          Already have an account?{" "}
          <LinkButton onClick={onSwitch}>Back to log in</LinkButton>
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
          autoComplete="new-password"
          required
          hint="Use at least 8 characters."
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />

        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}

        <SubmitButton loading={loading} loadingLabel="Creating account…">
          Create account
        </SubmitButton>
      </form>
    </CardLayout>
  );
}
