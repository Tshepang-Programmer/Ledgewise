import { useState, type FormEvent } from "react";

import { ApiError } from "../api";

/** Throw this from a form action to show its message to the user. */
export class FormError extends Error {}

/**
 * Wraps a form's submit action with loading and error state.
 * Server errors and FormErrors show their message; anything else
 * (like a network failure) shows a generic one.
 */
export function useFormSubmit(action: () => Promise<void>) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      await action();
    } catch (err) {
      setError(
        err instanceof ApiError || err instanceof FormError
          ? err.message
          : "Could not reach the server. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  return { handleSubmit, loading, error };
}
