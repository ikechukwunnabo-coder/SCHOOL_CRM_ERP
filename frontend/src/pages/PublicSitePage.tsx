import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { API_BASE_URL, apiFetch } from "../api/client";
import { ErrorBanner, LoadingState, PageHeading } from "../components/Feedback";
import { Panel } from "../components/Panel";

type Page = { slug: string; title: string; body: string; seo_title?: string; meta_description?: string; og_title?: string; og_description?: string; og_image_url?: string; featured_media?: PublicMedia | null };
type Post = { slug: string; title: string; excerpt: string; body: string; kind: string; published_at: string | null; event_date: string | null; seo_title?: string; meta_description?: string; og_title?: string; og_description?: string; og_image_url?: string; featured_media?: PublicMedia | null };
type MenuItem = { label: string; url: string; order: number };
type HomeSection = { title: string; body: string; link_label: string; link_url: string; order: number };
type PublicMedia = { id: string; title: string; alt_text: string; content_type: string; src: string };
type Redirect = { from_path: string; to_path: string; is_permanent: boolean };
type CalendarMonth = { year: number; month: number };

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function initialCalendarMonth(posts: Post[]): CalendarMonth {
  const dates = posts
    .filter((p) => p.kind === "event" && p.event_date && /^\d{4}-\d{2}-\d{2}$/.test(p.event_date))
    .map((p) => p.event_date as string)
    .sort();
  if (dates.length) {
    const [year, month] = dates[0].split("-").map(Number);
    return { year, month: month - 1 };
  }
  const now = new Date();
  return { year: now.getFullYear(), month: now.getMonth() };
}

function calendarWeeks(year: number, month: number): (number | null)[][] {
  const leading = new Date(Date.UTC(year, month, 1)).getUTCDay();
  const days = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const cells: (number | null)[] = Array.from({ length: leading }, () => null);
  for (let day = 1; day <= days; day += 1) cells.push(day);
  while (cells.length % 7 !== 0) cells.push(null);
  return Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));
}

function dateKey(year: number, month: number, day: number) {
  return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function safePublicHref(url: string, publicQuery: string): string | null {
  const link = (url || "").trim();
  if (!link) return null;
  if (/^https?:\/\//i.test(link)) return link;
  if (!link.startsWith("/") || link.startsWith("//") || link.includes("\\")) return null;
  const [path, hash] = link.split("#", 2);
  const [pathname, search = ""] = path.split("?", 2);
  const fragment = hash ? `#${hash}` : "";
  const institution = new URLSearchParams(publicQuery).get("institution");
  if (pathname === "/" || pathname === "/public/site") {
    const params = new URLSearchParams(search);
    if (institution && !params.has("institution")) params.set("institution", institution);
    const query = params.toString() ? `?${params.toString()}` : "";
    return `/public/site${query}${fragment}`;
  }
  if (pathname.startsWith("/public/")) {
    const params = new URLSearchParams(search);
    if (institution && !params.has("institution")) params.set("institution", institution);
    const query = params.toString() ? `?${params.toString()}` : "";
    return `${pathname}${query}${fragment}`;
  }
  const params = new URLSearchParams();
  params.set("path", `${pathname}${search ? `?${search}` : ""}`);
  if (institution) params.set("institution", institution);
  return `/public/site?${params.toString()}${fragment}`;
}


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

type PublicSiteFocus = "all" | "events" | "gallery";

export function PublicSitePage({ focus = "all" }: { focus?: PublicSiteFocus }) {
  const location = useLocation();
  const [pages, setPages] = useState<Page[]>([]);
  const [posts, setPosts] = useState<Post[]>([]);
  const [menu, setMenu] = useState<MenuItem[]>([]);
  const [homeSections, setHomeSections] = useState<HomeSection[]>([]);
  const [publicMedia, setPublicMedia] = useState<PublicMedia[]>([]);
  const [calendarMonth, setCalendarMonth] = useState<CalendarMonth | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const institution = new URLSearchParams(location.search || window.location.search).get("institution");
  const publicQuery = institution ? `?institution=${encodeURIComponent(institution)}` : "";
  const sitemapHref = `${API_BASE_URL}/cms/public/sitemap/${publicQuery}`;
  const feedHref = `${API_BASE_URL}/cms/public/feed/${publicQuery}`;
  const eventsHref = `/public/events${publicQuery}`;
  const galleryHref = `/public/gallery${publicQuery}`;
  const siteHref = `/public/site${publicQuery}`;
  const publicImages = publicMedia.filter((item) => item.content_type.startsWith("image/"));
  const publicDocuments = publicMedia.filter((item) => item.content_type === "application/pdf");
  useEffect(() => {
    const params = new URLSearchParams(location.search || window.location.search);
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
    if (loading || calendarMonth) return;
    setCalendarMonth(initialCalendarMonth(posts));
  }, [loading, posts, calendarMonth]);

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
  const month = calendarMonth ?? initialCalendarMonth(posts);
  const weeks = calendarWeeks(month.year, month.month);
  const eventsByDay = new Map<string, Post[]>();
  posts
    .filter((p) => p.kind === "event" && p.event_date && /^\d{4}-\d{2}-\d{2}$/.test(p.event_date))
    .forEach((p) => {
      const key = p.event_date as string;
      eventsByDay.set(key, [...(eventsByDay.get(key) || []), p]);
    });
  const monthPrefix = `${month.year}-${String(month.month + 1).padStart(2, "0")}-`;
  const monthEvents = posts.filter((p) => p.kind === "event" && p.event_date?.startsWith(monthPrefix));
  const shiftMonth = (offset: number) => {
    const next = new Date(Date.UTC(month.year, month.month + offset, 1));
    setCalendarMonth({ year: next.getUTCFullYear(), month: next.getUTCMonth() });
  };

  const pageTitle = focus === "events" ? "Public events" : focus === "gallery" ? "Public gallery" : "Public website";
  const pageDescription = focus === "events"
    ? "Published public events and calendar."
    : focus === "gallery"
      ? "Published public gallery images."
      : "Published public CMS pages, posts, and menu.";

  return (
    <div className="page-stack">
      <PageHeading title={pageTitle} description={pageDescription} />
      <ErrorBanner message={error} />
      {focus === "all" ? (
        <Panel title="Menu">
          {loading ? <LoadingState /> : (
            <ul aria-label="Public menu">
              {menu.map((item) => {
                const href = safePublicHref(item.url, publicQuery);
                return (
                  <li key={`${item.order}-${item.url}`}>
                    {href ? <a href={href}>{item.label}</a> : <span>{item.label}</span>}
                    {" "}<span className="muted small">{item.url}</span>
                  </li>
                );
              })}
              {!menu.length ? <li className="muted">No published menu items.</li> : null}
            </ul>
          )}
        </Panel>
      ) : null}
      {focus === "all" ? (
        <Panel title="Homepage sections">
          {loading ? <LoadingState /> : homeSections.map((s) => (
            <article key={`${s.order}-${s.title}`} className="card">
              <h3>{s.title}</h3>
              {s.body ? <p>{s.body}</p> : null}
              {s.link_url ? (
                <p>
                  {safePublicHref(s.link_url, publicQuery)
                    ? <a href={safePublicHref(s.link_url, publicQuery) as string}>{s.link_label || s.link_url}</a>
                    : <span className="muted">{s.link_label || s.link_url}</span>}
                </p>
              ) : null}
            </article>
          ))}
          {!loading && !homeSections.length ? <p className="muted">No published homepage sections.</p> : null}
        </Panel>
      ) : null}
      {focus !== "events" ? (
        <Panel title="Gallery">
          {loading ? <LoadingState /> : (
            <div className="grid">
              {publicImages.map((item) => (
                <figure key={item.id} className="card">
                  <img src={`${API_BASE_URL}${item.src}`} alt={item.alt_text || item.title} />
                  <figcaption>{item.title}</figcaption>
                </figure>
              ))}
            </div>
          )}
          {!loading && !publicImages.length ? <p className="muted">No public gallery images.</p> : null}
        </Panel>
      ) : null}
      {focus !== "events" ? (
        <Panel title="Documents">
          {loading ? <LoadingState /> : (
            <ul aria-label="Public documents">
              {publicDocuments.map((item) => (
                <li key={item.id}>
                  <a href={`${API_BASE_URL}${item.src}`} download>{item.title || item.alt_text || "Download document"}</a>
                </li>
              ))}
            </ul>
          )}
          {!loading && !publicDocuments.length ? <p className="muted">No public documents.</p> : null}
        </Panel>
      ) : null}
      {focus === "all" ? (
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
      ) : null}
      {focus === "all" ? (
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
      ) : null}
      {focus !== "gallery" ? (
        <Panel title="Calendar" actions={
          <div className="panel-actions">
            <button type="button" className="small-button secondary" onClick={() => shiftMonth(-1)}>Previous month</button>
            <button type="button" className="small-button secondary" onClick={() => shiftMonth(1)}>Next month</button>
          </div>
        }>
        {loading ? <LoadingState /> : (
          <table className="calendar-grid" aria-label="Event calendar">
            <caption>{MONTHS[month.month]} {month.year}</caption>
            <thead>
              <tr>{WEEKDAYS.map((day) => <th key={day} scope="col">{day}</th>)}</tr>
            </thead>
            <tbody>
              {weeks.map((week, weekIndex) => (
                <tr key={weekIndex}>
                  {week.map((day, dayIndex) => {
                    const key = day ? dateKey(month.year, month.month, day) : null;
                    const dayEvents = key ? eventsByDay.get(key) || [] : [];
                    return (
                      <td key={dayIndex} className={dayEvents.length ? "calendar-event-day" : undefined}>
                        {day ? (
                          <div className="calendar-day">
                            <span className="muted small">{day}</span>
                            {dayEvents.map((event) => (
                              <a key={event.slug} href={`#event-${event.slug}`}>{event.title}</a>
                            ))}
                          </div>
                        ) : null}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {!loading && !monthEvents.length ? <p className="muted">No events scheduled for {MONTHS[month.month]} {month.year}.</p> : null}
        </Panel>
      ) : null}
      {focus !== "gallery" ? (
        <Panel title="Events">
        {loading ? <LoadingState /> : posts.filter((p) => p.kind === "event").sort((a, b) => (a.event_date || "9999-99-99").localeCompare(b.event_date || "9999-99-99")).map((p) => (
          <article id={`event-${p.slug}`} key={p.slug} className="card">
            {p.featured_media ? <img src={`${API_BASE_URL}${p.featured_media.src}`} alt={p.featured_media.alt_text || p.featured_media.title} /> : null}
            <p className="muted small">Event{p.event_date ? ` - ${p.event_date}` : ""}{p.published_at ? ` - Published ${p.published_at.slice(0, 10)}` : ""}</p>
            <h3>{p.title}</h3>
            <p>{p.excerpt || p.body}</p>
          </article>
        ))}
        {!loading && !posts.some((p) => p.kind === "event") ? <p className="muted">No published events.</p> : null}
        </Panel>
      ) : null}
      {focus === "all" ? (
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
      ) : null}
      <Panel title="Discovery">
        <ul aria-label="Public discovery links">
          {focus !== "all" ? <li><a href={siteHref}>Public site home</a></li> : null}
          {focus !== "events" ? <li><a href={eventsHref}>Events calendar</a></li> : null}
          {focus !== "gallery" ? <li><a href={galleryHref}>Gallery</a></li> : null}
          <li><a href={sitemapHref}>Sitemap (XML)</a></li>
          <li><a href={feedHref}>RSS feed</a></li>
        </ul>
      </Panel>
    </div>
  );
}
