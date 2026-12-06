import "./PlaceholderPage.css";

type PlaceholderPageProps = { title: string; description: string };

export default function PlaceholderPage({ title, description }: PlaceholderPageProps) {
  return (
    <>
      <header className="page-header">
        <h1 className="page-title">{title}</h1>
        <p className="page-description">{description}</p>
      </header>
      <section className="empty-state">
        <p className="empty-state-title">Coming soon</p>
        <p className="empty-state-text">This page is planned but not built yet.</p>
      </section>
    </>
  );
}