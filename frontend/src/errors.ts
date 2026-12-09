import { ApiError } from "./api";

// The API's own message when there is one; otherwise a generic fallback.
export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}