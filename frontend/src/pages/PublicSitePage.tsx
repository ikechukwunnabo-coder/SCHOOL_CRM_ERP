import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { ErrorBanner, LoadingState, PageHeading } from "../components/Feedback";
import { Panel } from "../components/Panel";

type Page = { slug: string; title: string; body: string };
type Post = { slug: string; title: string; excerpt: string; body: string; kind: string; published_at: string | null; event_date: string | null };
type MenuItem = { label: string; url: string; order: number };

export function PublicSitePage() {
  const [pages, setPages] = useState<Page[]>([]);
  const [posts, setPosts] = useState<Post[]>([]);
  const [menu, setMenu] = useState<MenuItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const inst = new URLSearchParams(window.location.search).get("institution");
    const q = inst ? `?institution=${encodeURIComponent(inst)}` : "";
    Promise.all([
      apiFetch<Page[]>(`/cms/public/pages/${q}`),
      apiFetch<Post[]>(`/cms/public/posts/${q}`),
      apiFetch<MenuItem[]>(`/cms/public/menu/${q}`),
    ])
      .then(([p, n, m]) => {
        setPages(p);
        setPosts(n);
        setMenu(m);
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);
  return (
    <div className="page-stack">
      <PageHeading title="Public website" description="Published public CMS pages, posts, and menu." />
      <ErrorBanner message={error} />
      <Panel title="Menu">
        {loading ? <LoadingState /> : (
          <ul aria-label="Public menu">
            {menu.map((item) => <li key={`${item.order}-${item.url}`}>{item.label} <span className="muted">{item.url}</span></li>)}
            {!menu.length ? <li className="muted">No published menu items.</li> : null}
          </ul>
        )}
      </Panel>
      <Panel title="Pages">
        {loading ? <LoadingState /> : pages.map((p) => <article key={p.slug} className="card"><h3>{p.title}</h3><p>{p.body}</p></article>)}
        {!loading && !pages.length ? <p className="muted">No published pages.</p> : null}
      </Panel>
      <Panel title="Posts">
        {loading ? <LoadingState /> : posts.map((p) => (
          <article key={p.slug} className="card">
            <p className="muted small">{p.kind}{p.published_at ? ` · ${p.published_at.slice(0, 10)}` : ""}{p.event_date ? ` · Event: ${p.event_date}` : ""}</p>
            <h3>{p.title}</h3>
            <p>{p.excerpt || p.body}</p>
          </article>
        ))}
        {!loading && !posts.length ? <p className="muted">No published posts.</p> : null}
      </Panel>
    </div>
  );
}
