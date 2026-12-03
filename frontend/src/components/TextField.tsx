import { useId, useState, type InputHTMLAttributes } from "react";

import "./forms.css";

type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  hint?: string;
};

export default function TextField({
  label,
  hint,
  type,
  ...inputProps
}: TextFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const [revealed, setRevealed] = useState(false);
  const isPassword = type === "password";

  return (
    <div className="field">
      <label className="field-label" htmlFor={id}>
        {label}
      </label>
      <div className="field-control">
        <input
          className={
            isPassword ? "field-input field-input--with-toggle" : "field-input"
          }
          {...inputProps}
          id={id}
          type={isPassword && revealed ? "text" : type}
          aria-describedby={hint ? hintId : undefined}
        />
        {isPassword && (
          <button
            className="field-toggle"
            type="button"
            onClick={() => setRevealed((value) => !value)}
            aria-pressed={revealed}
            aria-label={revealed ? "Hide password" : "Show password"}
          >
            {revealed ? "Hide" : "Show"}
          </button>
        )}
      </div>
      {hint && (
        <p className="field-hint" id={hintId}>
          {hint}
        </p>
      )}
    </div>
  );
}