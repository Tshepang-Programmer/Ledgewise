import type { ButtonHTMLAttributes } from "react";

import "./forms.css";

export default function LinkButton(
  props: ButtonHTMLAttributes<HTMLButtonElement>,
) {
  return <button type="button" className="link-button" {...props} />;
}