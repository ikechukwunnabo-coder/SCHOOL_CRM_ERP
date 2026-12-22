import { useEffect, useState } from "react";
import { API_BASE_URL, apiFetch } from "../api/client";
import { ErrorBanner, LoadingState, PageHeading } from "../components/Feedback";
import { Panel } from "../components/Panel";

type Page = { slug: string; title: string; body: string; seo_title?: string; meta_description?: string; og_title?: string; og_description?: string; og_image_url?: string; featured_media?: PublicMedia | null };
type Post = { slug: string; title: string; excerpt: string; body: string; kind: string; published_at: string | null; event_date: string | null; seo_title?: string; meta_description?: string; og_title?: string; og_description?: string; og_image_url?: string; featured_media?: PublicMedia | null };
type MenuItem = { label: string; url: string; order: number };
type HomeSection = { title: string; body: string; link_label: string; link_url: string; order: number };
type PublicMedia = { id: string; title: string; alt_text: string; content_type: string; src: string };
type Redirect = { from_path: string; to_path: string; is_permanent: boolean };


function upsertMeta(selector: string, attrs: Record<string, string>, content: string) {
  let el = document.head.querySelector<HTMLMetaElement>(selector);
  if (!el) {
    const meta = document.createElement("meta");
    Object.entries(attrs).forEach(([k, v]) => meta.setAttribute(k, v));
    document.head.appendChild(meta);
    el = meta;
  }
  el.setAttribute("content", content);
}

function upsertLink(selector: string, attrs: Record<string, string>) {
  let el = document.head.querySelector<HTMLLinkElement>(selector);
  if (!el) {
    el = document.createElement("link");
    document.head.appendChild(el);
  }
  Object.entries(attrs).forEach(([k, v]) => el?.setAttribute(k, v));
}

export function PublicSitePage() {
  const [pages, setPages] = useState<Page[]>([]);
  const [posts, setPosts] = useState<Post[]>([]);
  const [menu, setMenu] = useState<MenuItem[]>([]);
  const [homeSections, setHomeSections] = useState<HomeSection[]>([]);
  const [publicMedia, setPublicMedia] = useState<PublicMedia[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const institution = new URLSearchParams(window.location.search).get("institution");
  const publicQuery = institution ? `?institution=${encodeURIComponent(institution)}` : "";
  const sitemapHref = `${API_BASE_URL}/cms/public/sitemap/${publicQuery}`;
  const feedHref = `${API_BASE_URL}/cms/public/feed/${publicQuery}`;
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const inst = params.get("institution");
    const q = inst ? `?institution=${encodeURIComponent(inst)}` : "";
    const redirectPath = params.get("path") || window.location.pathname;
    const redirectQuery = `?path=${encodeURIComponent(redirectPath)}${inst ? `&institution=${encodeURIComponent(inst)}` : ""}`;
    void apiFetch<Redirect>(`/cms/public/redirects/${redirectQuery}`)
      .then((redirect) => {
        if (redirect?.to_path) window.location.replace(redirect.to_path);
      })
      .catch(() => undefined);
    Promise.all([
      apiFetch<Page[]>(`/cms/public/pages/${q}`),
      apiFetch<Post[]>(`/cms/public/posts/${q}`),
      apiFetch<MenuItem[]>(`/cms/public/menu/${q}`),
      apiFetch<HomeSection[]>(`/cms/public/home-sections/${q}`),
      apiFetch<PublicMedia[]>(`/cms/public/media/${q}`),
    ])
      .then(([p, n, m, h, g]) => {
        setPages(p);
        setPosts(n);
        setMenu(m);
        setHomeSections(h);
        setPublicMedia(g);
      })

      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    upsertLink('link[rel="sitemap"]', {
      rel: "sitemap",
      type: "application/xml",
      href: sitemapHref,
    });
    upsertLink('link[rel="alternate"][type="application/rss+xml"]', {
      rel: "alternate",
      type: "application/rss+xml",
      title: "Public CMS posts",
      href: feedHref,
    });
  }, [sitemapHref, feedHref]);

  useEffect(() => {
    const primary: Page | Post | undefined = pages[0] || posts[0];
    if (!primary) return;
    const seoTitle = primary.seo_title || primary.title;
    const description = (primary.meta_description || ("excerpt" in primary ? primary.excerpt : "") || "") as string;
    const ogTitle = primary.og_title || seoTitle;
    const ogDescription = (primary.og_description || description) as string;
    document.title = seoTitle;
    if (description) upsertMeta('meta[name="description"]', { name: "description" }, description);
    if (ogTitle) upsertMeta('meta[property="og:title"]', { property: "og:title" }, ogTitle);
    if (ogDescription) upsertMeta('meta[property="og:description"]', { property: "og:description" }, ogDescription);
    if (primary.og_image_url) upsertMeta('meta[property="og:image"]', { property: "og:image" }, primary.og_image_url);
  }, [pages, posts]);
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
      <Panel title="Homepage sections">
        {loading ? <LoadingState /> : homeSections.map((s) => (
          <article key={`${s.order}-${s.title}`} className="card">
            <h3>{s.title}</h3>
            {s.body ? <p>{s.body}</p> : null}
            {s.link_url ? <p><a href={s.link_url}>{s.link_label || s.link_url}</a></p> : null}
          </article>
        ))}
        {!loading && !homeSections.length ? <p className="muted">No published homepage sections.</p> : null}
      </Panel>
      <Panel title="Gallery">
        {loading ? <LoadingState /> : (
          <div className="grid">
            {publicMedia.map((item) => (
              <figure key={item.id} className="card">
                <img src={`${API_BASE_URL}${item.src}`} alt={item.alt_text || item.title} />
                <figcaption>{item.title}</figcaption>
              </figure>
            ))}
          </div>
        )}
        {!loading && !publicMedia.length ? <p className="muted">No public gallery images.</p> : null}
      </Panel>
      <Panel title="Pages">
        {loading ? <LoadingState /> : pages.map((p) => (
          <article key={p.slug} className="card">
            {p.featured_media ? <img src={`${API_BASE_URL}${p.featured_media.src}`} alt={p.featured_media.alt_text || p.featured_media.title} /> : null}
            <h3>{p.title}</h3>
            <p>{p.body}</p>
          </article>
        ))}
        {!loading && !pages.length ? <p className="muted">No published pages.</p> : null}
      </Panel>
      <Panel title="News">
        {loading ? <LoadingState /> : posts.filter((p) => p.kind === "news").map((p) => (
          <article key={p.slug} className="card">
            {p.featured_media ? <img src={`${API_BASE_URL}${p.featured_media.src}`} alt={p.featured_media.alt_text || p.featured_media.title} /> : null}
            <p className="muted small">News{p.published_at ? ` - ${p.published_at.slice(0, 10)}` : ""}</p>
            <h3>{p.title}</h3>
            <p>{p.excerpt || p.body}</p>
          </article>
        ))}
        {!loading && !posts.some((p) => p.kind === "news") ? <p className="muted">No published news.</p> : null}
      </Panel>
      <Panel title="Events">
        {loading ? <LoadingState /> : posts.filter((p) => p.kind === "event").sort((a, b) => (a.event_date || "9999-99-99").localeCompare(b.event_date || "9999-99-99")).map((p) => (
          <article key={p.slug} className="card">
            {p.featured_media ? <img src={`${API_BASE_URL}${p.featured_media.src}`} alt={p.featured_media.alt_text || p.featured_media.title} /> : null}
            <p className="muted small">Event{p.event_date ? ` - ${p.event_date}` : ""}{p.published_at ? ` - Published ${p.published_at.slice(0, 10)}` : ""}</p>
            <h3>{p.title}</h3>
            <p>{p.excerpt || p.body}</p>
          </article>
        ))}
        {!loading && !posts.some((p) => p.kind === "event") ? <p className="muted">No published events.</p> : null}
      </Panel>
      <Panel title="Announcements">
        {loading ? <LoadingState /> : posts.filter((p) => p.kind === "notice").map((p) => (
          <article key={p.slug} className="card">
            {p.featured_media ? <img src={`${API_BASE_URL}${p.featured_media.src}`} alt={p.featured_media.alt_text || p.featured_media.title} /> : null}
            <p className="muted small">Announcement{p.published_at ? ` - ${p.published_at.slice(0, 10)}` : ""}</p>
            <h3>{p.title}</h3>
            <p>{p.excerpt || p.body}</p>
          </article>
        ))}
        {!loading && !posts.some((p) => p.kind === "notice") ? <p className="muted">No published announcements.</p> : null}
      </Panel>
      <Panel title="Discovery">
        <ul aria-label="Public discovery links">
          <li><a href={sitemapHref}>Sitemap (XML)</a></li>
          <li><a href={feedHref}>RSS feed</a></li>
        </ul>
      </Panel>
    </div>
  );
}
