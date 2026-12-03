import { useId, type ReactNode } from "react";

import "./CardLayout.css";
import Logo from "./Logo";
import ThemeSelector from "./ThemeSelector";

type CardLayoutProps = {
  title: string;
  description: string;
  footer?: ReactNode;
  children: ReactNode;
};

export default function CardLayout({
  title,
  description,
  footer,
  children,
}: CardLayoutProps) {
  const titleId = useId();

  return (
    <main className="card-page">
      <div className="card-shell">
        <ThemeSelector />
        <section className="card" aria-labelledby={titleId}>
          <Logo />
          <h1 className="card-title" id={titleId}>
            {title}
          </h1>
          <p className="card-description">{description}</p>
          {children}
          {footer && <p className="card-footer">{footer}</p>}
        </section>
      </div>
    </main>
  );
}