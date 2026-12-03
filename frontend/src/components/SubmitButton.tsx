import "./forms.css";
import type { ReactNode } from "react";

type SubmitButtonProps = {
  loading: boolean;
  loadingLabel: string;
  children: ReactNode;
};

export default function SubmitButton({
  loading,
  loadingLabel,
  children,
}: SubmitButtonProps) {
  return (
    <button className="button" type="submit" disabled={loading} aria-busy={loading}>
      {loading ? loadingLabel : children}
    </button>
  );
}