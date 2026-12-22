import { useEffect, useRef, useState } from "react";
import { apiFetch } from "../api/client";
import { apiPost, errorMessage } from "../api/resources";
import { can } from "../auth/permissions";
import { useAuth } from "../auth/AuthContext";
import { ErrorBanner, LoadingState, Notice, PageHeading, StatusBadge } from "../components/Feedback";
import { Panel } from "../components/Panel";

type Page = { id: string; slug: string; title: string; body: string; status: string; is_public: boolean; featured_media?: string | null; scheduled_publish_at?: string | null; seo_title?: string; meta_description?: string; og_title?: string; og_description?: string; og_image_url?: string };
type Post = { id: string; slug: string; title: string; excerpt: string; body: string; kind: string; status: string; published_at: string | null; featured_media?: string | null; scheduled_publish_at?: string | null; event_date: string | null; seo_title?: string; meta_description?: string; og_title?: string; og_description?: string; og_image_url?: string };
type MenuItem = { id: string; label: string; url: string; order: number; is_public: boolean; is_active: boolean };
type Redirect = { id: string; from_path: string; to_path: string; is_permanent: boolean };
type MediaAsset = { id: string; title: string; original_name: string; content_type: string; size: number; is_public: boolean; alt_text: string; created_at: string };
type HomeSection = { id: string; title: string; body: string; link_label: string; link_url: string; order: number; is_public: boolean; is_active: boolean };
type MenuForm = { label: string; url: string; order: string; is_public: boolean; is_active: boolean };
type HistoryEntry = { id: string; action: string; actor_email: string; change_summary: { from_status?: string; to_status?: string }; reason: string; created_at: string };
type HistoryView = { kind: "pages" | "posts"; title: string; entries: HistoryEntry[] };
type RevisionSnapshot = { title: string; slug: string; body?: string; excerpt?: string; kind?: string; status: string; published_at: string | null; scheduled_publish_at?: string | null; is_public?: boolean; event_date?: string | null };
type RevisionEntry = { id: string; version: number; snapshot: RevisionSnapshot; created_by_email: string; created_at: string };
type RevisionView = { kind: "pages" | "posts"; id: string; title: string; entries: RevisionEntry[] };
type ScheduleView = { kind: "pages" | "posts"; id: string; title: string; scheduled_publish_at: string | null };
type PreviewView = { kind: "pages" | "posts"; title: string; slug: string; body: string; excerpt?: string | null; itemKind?: string; status: string; eventDate?: string | null; isPublic?: boolean; scheduledAt?: string | null; seoTitle?: string; metaDescription?: string; ogTitle?: string; ogDescription?: string; ogImageUrl?: string };

function rowsFrom<T>(data: { results?: T[] } | T[]): T[] {
  return Array.isArray(data) ? data : data.results || [];
}

export function CmsAdminPage() {
  const { user } = useAuth();
  const [pages, setPages] = useState<Page[]>([]);
  const [posts, setPosts] = useState<Post[]>([]);
  const [menuItems, setMenuItems] = useState<MenuItem[]>([]);
  const [redirects, setRedirects] = useState<Redirect[]>([]);
  const [mediaAssets, setMediaAssets] = useState<MediaAsset[]>([]);
  const [homeSections, setHomeSections] = useState<HomeSection[]>([]);
  const [history, setHistory] = useState<HistoryView | null>(null);
  const [revisions, setRevisions] = useState<RevisionView | null>(null);
  const [schedule, setSchedule] = useState<ScheduleView | null>(null);
  const [scheduleAt, setScheduleAt] = useState("");
  const [preview, setPreview] = useState<PreviewView | null>(null);
  const [compareLeft, setCompareLeft] = useState("");
  const [compareRight, setCompareRight] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [pageForm, setPageForm] = useState({ slug: "", title: "", body: "", status: "draft", is_public: true, featured_media: "", seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" });
  const [editingPageId, setEditingPageId] = useState<string | null>(null);
  const [postForm, setPostForm] = useState({ slug: "", title: "", excerpt: "", body: "", kind: "news", status: "draft", event_date: "", featured_media: "", seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" });
  const [editingPostId, setEditingPostId] = useState<string | null>(null);
  const [menuForm, setMenuForm] = useState<MenuForm>({ label: "", url: "", order: "0", is_public: true, is_active: true });
  const [editingMenuId, setEditingMenuId] = useState<string | null>(null);
  const [redirectForm, setRedirectForm] = useState({ from_path: "", to_path: "", is_permanent: true });
  const [editingRedirectId, setEditingRedirectId] = useState<string | null>(null);
  const [mediaTitle, setMediaTitle] = useState("");
  const [mediaAltText, setMediaAltText] = useState("");
  const [mediaIsPublic, setMediaIsPublic] = useState(false);
  const [mediaFile, setMediaFile] = useState<File | null>(null);
  const [editingMediaId, setEditingMediaId] = useState<string | null>(null);
  const mediaFileInput = useRef<HTMLInputElement | null>(null);
  const [homeSectionForm, setHomeSectionForm] = useState({ title: "", body: "", link_label: "", link_url: "", order: "0", is_public: true, is_active: true });
  const [editingHomeSectionId, setEditingHomeSectionId] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setHistory(null);
    setRevisions(null);
    setSchedule(null);
    setScheduleAt("");
    setPreview(null);
    setCompareLeft("");
    setCompareRight("");
    try {
      const [pageData, postData, menuData, redirectData, mediaData, homeSectionData] = await Promise.all([
        apiFetch<{ results?: Page[] } | Page[]>("/cms/pages/"),
        apiFetch<{ results?: Post[] } | Post[]>("/cms/posts/"),
        apiFetch<{ results?: MenuItem[] } | MenuItem[]>("/cms/menu-items/"),
        apiFetch<{ results?: Redirect[] } | Redirect[]>("/cms/redirects/"),
        apiFetch<{ results?: MediaAsset[] } | MediaAsset[]>("/cms/media/"),
        apiFetch<{ results?: HomeSection[] } | HomeSection[]>("/cms/home-sections/"),
      ]);
      setPages(rowsFrom(pageData));
      setPosts(rowsFrom(postData));
      setMenuItems(rowsFrom(menuData));
      setRedirects(rowsFrom(redirectData));
      setMediaAssets(rowsFrom(mediaData));
      setHomeSections(rowsFrom(homeSectionData));
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => { void load(); }, []);

  const savePage = async () => {
    setError(null); setNotice(null);
    const payload = { ...pageForm, featured_media: pageForm.featured_media || null };
    try {
      if (editingPageId) {
        await apiFetch<void>(`/cms/pages/${editingPageId}/`, { method: "PATCH", body: JSON.stringify(payload) });
        setNotice("Page updated.");
      } else {
        await apiPost("/cms/pages/", payload);
        setNotice("Page created.");
      }
      setEditingPageId(null);
      setPageForm({ slug: "", title: "", body: "", status: "draft", is_public: true, featured_media: "", seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" });
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const editPage = (row: Page) => {
    setError(null); setNotice(null);
    setEditingPageId(row.id);
    setPageForm({ slug: row.slug, title: row.title, body: row.body, status: row.status, is_public: row.is_public, featured_media: row.featured_media || "", seo_title: row.seo_title || "", meta_description: row.meta_description || "", og_title: row.og_title || "", og_description: row.og_description || "", og_image_url: row.og_image_url || "" });
  };
  const publishPage = async (id: string) => {
    setError(null); setNotice(null);
    try { await apiPost(`/cms/pages/${id}/publish/`); setNotice("Page published."); await load(); }
    catch (e) { setError(errorMessage(e)); }
  };
  const changePageStatus = async (id: string, action: "unpublish" | "archive") => {
    setError(null); setNotice(null);
    try {
      await apiPost(`/cms/pages/${id}/${action}/`);
      setNotice(action === "unpublish" ? "Page unpublished." : "Page archived.");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const savePost = async () => {
    setError(null); setNotice(null);
    try {
      const payload = { ...postForm, event_date: postForm.event_date || null, featured_media: postForm.featured_media || null };
      if (editingPostId) {
        await apiFetch<void>(`/cms/posts/${editingPostId}/`, { method: "PATCH", body: JSON.stringify(payload) });
        setNotice("Post updated.");
      } else {
        await apiPost("/cms/posts/", payload);
        setNotice("Post created.");
      }
      setEditingPostId(null);
      setPostForm({ slug: "", title: "", excerpt: "", body: "", kind: "news", status: "draft", event_date: "", featured_media: "", seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" });
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const editPost = (row: Post) => {
    setError(null); setNotice(null);
    setEditingPostId(row.id);
    setPostForm({ slug: row.slug, title: row.title, excerpt: row.excerpt, body: row.body, kind: row.kind, status: row.status, event_date: row.event_date || "", featured_media: row.featured_media || "", seo_title: row.seo_title || "", meta_description: row.meta_description || "", og_title: row.og_title || "", og_description: row.og_description || "", og_image_url: row.og_image_url || "" });
  };
  const publishPost = async (id: string) => {
    setError(null); setNotice(null);
    try { await apiPost(`/cms/posts/${id}/publish/`); setNotice("Post published."); await load(); }
    catch (e) { setError(errorMessage(e)); }
  };
  const changePostStatus = async (id: string, action: "unpublish" | "archive") => {
    setError(null); setNotice(null);
    try {
      await apiPost(`/cms/posts/${id}/${action}/`);
      setNotice(action === "unpublish" ? "Post unpublished." : "Post archived.");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const submitForReview = async (kind: "pages" | "posts", id: string) => {
    setError(null); setNotice(null);
    try {
      await apiPost(`/cms/${kind}/${id}/submit_for_review/`);
      setNotice(kind === "pages" ? "Page submitted for review." : "Post submitted for review.");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const reviewDecision = async (kind: "pages" | "posts", id: string, action: "approve" | "reject") => {
    setError(null); setNotice(null);
    try {
      await apiPost(`/cms/${kind}/${id}/${action}/`);
      setNotice(
        kind === "pages"
          ? action === "approve" ? "Page approved." : "Page returned to draft."
          : action === "approve" ? "Post approved." : "Post returned to draft.",
      );
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const viewHistory = async (kind: "pages" | "posts", id: string, title: string) => {
    setError(null); setNotice(null);
    try {
      const entries = await apiFetch<HistoryEntry[]>(`/cms/${kind}/${id}/history/`);
      setHistory({ kind, title, entries });
    } catch (e) { setError(errorMessage(e)); }
  };
  const viewRevisions = async (kind: "pages" | "posts", id: string, title: string) => {
    setError(null); setNotice(null);
    try {
      const entries = await apiFetch<RevisionEntry[]>(`/cms/${kind}/${id}/revisions/`);
      setRevisions({ kind, id, title, entries });
      setCompareLeft(entries[0]?.id || "");
      setCompareRight(entries[1]?.id || entries[0]?.id || "");
    } catch (e) { setError(errorMessage(e)); }
  };
  const openPreview = (kind: "pages" | "posts", row: Page | Post) => {
    setError(null); setNotice(null);
    setPreview({
      kind,
      title: row.title,
      slug: row.slug,
      body: row.body,
      excerpt: "excerpt" in row ? row.excerpt : null,
      itemKind: "kind" in row ? row.kind : undefined,
      status: row.status,
      eventDate: "event_date" in row ? row.event_date : null,
      isPublic: "is_public" in row ? row.is_public : undefined,
      scheduledAt: row.scheduled_publish_at || null,
      seoTitle: row.seo_title,
      metaDescription: row.meta_description,
      ogTitle: row.og_title,
      ogDescription: row.og_description,
      ogImageUrl: row.og_image_url,
    });
  };
  const openSchedule = (kind: "pages" | "posts", id: string, title: string, scheduledAt: string | null | undefined) => {
    setError(null); setNotice(null);
    setSchedule({ kind, id, title, scheduled_publish_at: scheduledAt || null });
    setScheduleAt(scheduledAt ? scheduledAt.slice(0, 16) : "");
  };
  const saveSchedule = async () => {
    if (!schedule) return;
    setError(null); setNotice(null);
    try {
      const scheduled_publish_at = new Date(scheduleAt).toISOString();
      await apiPost(`/cms/${schedule.kind}/${schedule.id}/schedule/`, { scheduled_publish_at });
      setNotice(schedule.kind === "pages" ? "Page scheduled." : "Post scheduled.");
      setSchedule(null);
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const cancelSchedule = async (kind: "pages" | "posts", id: string) => {
    setError(null); setNotice(null);
    try {
      await apiPost(`/cms/${kind}/${id}/cancel_schedule/`);
      setNotice(kind === "pages" ? "Page schedule cancelled." : "Post schedule cancelled.");
      setSchedule(null);
      setScheduleAt("");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const restoreRevision = async (kind: "pages" | "posts", id: string, revisionId: string, version: number) => {
    setError(null); setNotice(null);
    try {
      await apiPost(`/cms/${kind}/${id}/revisions/${revisionId}/restore/`);
      setNotice(kind === "pages" ? `Page restored to v${version}.` : `Post restored to v${version}.`);
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const saveRedirect = async () => {
    setError(null); setNotice(null);
    try {
      if (editingRedirectId) {
        await apiFetch<void>(`/cms/redirects/${editingRedirectId}/`, { method: "PATCH", body: JSON.stringify(redirectForm) });
        setNotice("Redirect updated.");
      } else {
        await apiPost("/cms/redirects/", redirectForm);
        setNotice("Redirect created.");
      }
      setEditingRedirectId(null);
      setRedirectForm({ from_path: "", to_path: "", is_permanent: true });
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const editRedirect = (item: Redirect) => {
    setError(null); setNotice(null);
    setEditingRedirectId(item.id);
    setRedirectForm({ from_path: item.from_path, to_path: item.to_path, is_permanent: item.is_permanent });
  };
  const deleteRedirect = async (id: string) => {
    setError(null); setNotice(null);
    try {
      await apiFetch<void>(`/cms/redirects/${id}/`, { method: "DELETE" });
      if (editingRedirectId === id) { setEditingRedirectId(null); setRedirectForm({ from_path: "", to_path: "", is_permanent: true }); }
      setNotice("Redirect deleted.");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const formatMediaSize = (size: number) =>
    size < 1024 ? `${size} B` : size < 1024 * 1024 ? `${(size / 1024).toFixed(1)} KB` : `${(size / 1024 / 1024).toFixed(1)} MB`;
  const resetMediaForm = () => {
    setMediaTitle("");
    setMediaAltText("");
    setMediaIsPublic(false);
    setMediaFile(null);
    setEditingMediaId(null);
    if (mediaFileInput.current) mediaFileInput.current.value = "";
  };
  const saveMedia = async () => {
    setError(null); setNotice(null);
    if (editingMediaId) {
      try {
        await apiFetch<void>(`/cms/media/${editingMediaId}/`, {
          method: "PATCH",
          body: JSON.stringify({
            title: mediaTitle.trim(),
            is_public: mediaIsPublic,
            alt_text: mediaAltText,
          }),
        });
        setNotice("Media updated.");
        resetMediaForm();
        await load();
      } catch (e) { setError(errorMessage(e)); }
      return;
    }
    if (!mediaFile) { setError("Choose a file to upload."); return; }
    const payload = new FormData();
    payload.append("title", mediaTitle.trim() || mediaFile.name);
    payload.append("file", mediaFile);
    payload.append("is_public", mediaIsPublic ? "true" : "false");
    payload.append("alt_text", mediaAltText);
    try {
      await apiFetch<MediaAsset>("/cms/media/", { method: "POST", body: payload });
      setNotice("Media uploaded.");
      resetMediaForm();
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const editMedia = (item: MediaAsset) => {
    setError(null); setNotice(null);
    setEditingMediaId(item.id);
    setMediaTitle(item.title);
    setMediaAltText(item.alt_text || "");
    setMediaIsPublic(item.is_public);
    setMediaFile(null);
    if (mediaFileInput.current) mediaFileInput.current.value = "";
  };
  const deleteMedia = async (id: string) => {
    setError(null); setNotice(null);
    try {
      await apiFetch<void>(`/cms/media/${id}/`, { method: "DELETE" });
      if (editingMediaId === id) resetMediaForm();
      setNotice("Media deleted.");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const saveHomeSection = async () => {
    setError(null); setNotice(null);
    try {
      const payload = { ...homeSectionForm, order: Number(homeSectionForm.order || 0) };
      if (editingHomeSectionId) {
        await apiFetch<void>(`/cms/home-sections/${editingHomeSectionId}/`, { method: "PATCH", body: JSON.stringify(payload) });
        setNotice("Homepage section updated.");
      } else {
        await apiPost("/cms/home-sections/", payload);
        setNotice("Homepage section created.");
      }
      setEditingHomeSectionId(null);
      setHomeSectionForm({ title: "", body: "", link_label: "", link_url: "", order: "0", is_public: true, is_active: true });
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const editHomeSection = (item: HomeSection) => {
    setError(null); setNotice(null);
    setEditingHomeSectionId(item.id);
    setHomeSectionForm({ title: item.title, body: item.body, link_label: item.link_label, link_url: item.link_url, order: String(item.order), is_public: item.is_public, is_active: item.is_active });
  };
  const deleteHomeSection = async (id: string) => {
    setError(null); setNotice(null);
    try {
      await apiFetch<void>(`/cms/home-sections/${id}/`, { method: "DELETE" });
      if (editingHomeSectionId === id) { setEditingHomeSectionId(null); setHomeSectionForm({ title: "", body: "", link_label: "", link_url: "", order: "0", is_public: true, is_active: true }); }
      setNotice("Homepage section deleted.");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const saveMenuItem = async () => {
    setError(null); setNotice(null);
    try {
      const payload = { ...menuForm, order: Number(menuForm.order || 0) };
      if (editingMenuId) {
        await apiFetch<void>(`/cms/menu-items/${editingMenuId}/`, { method: "PATCH", body: JSON.stringify(payload) });
        setNotice("Menu item updated.");
      } else {
        await apiPost("/cms/menu-items/", payload);
        setNotice("Menu item created.");
      }
      setEditingMenuId(null);
      setMenuForm({ label: "", url: "", order: "0", is_public: true, is_active: true });
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };
  const editMenuItem = (item: MenuItem) => {
    setError(null); setNotice(null);
    setEditingMenuId(item.id);
    setMenuForm({ label: item.label, url: item.url, order: String(item.order), is_public: item.is_public, is_active: item.is_active });
  };
  const deleteMenuItem = async (id: string) => {
    setError(null); setNotice(null);
    try {
      await apiFetch<void>(`/cms/menu-items/${id}/`, { method: "DELETE" });
      if (editingMenuId === id) { setEditingMenuId(null); setMenuForm({ label: "", url: "", order: "0", is_public: true, is_active: true }); }
      setNotice("Menu item deleted.");
      await load();
    } catch (e) { setError(errorMessage(e)); }
  };

  if (!can(user, "cms", "view")) return <section className="card"><h2>Not available</h2></section>;
  return (
    <div className="page-stack">
      <PageHeading title="CMS" description="Manage public website pages, posts, menu items, homepage sections, redirects, and media." />
      <ErrorBanner message={error} /><Notice message={notice} />

      {can(user, "cms", "create") || (editingPageId && can(user, "cms", "update")) ? (
        <Panel title={editingPageId ? "Edit page" : "Create page"}>
          <div className="form-grid">
            <label>Slug<input value={pageForm.slug} onChange={(e) => setPageForm({ ...pageForm, slug: e.target.value })} /></label>
            <label>Title<input value={pageForm.title} onChange={(e) => setPageForm({ ...pageForm, title: e.target.value })} /></label>
            <label>Body<textarea value={pageForm.body} onChange={(e) => setPageForm({ ...pageForm, body: e.target.value })} /></label>
            <label>Featured media<select aria-label="Page featured media" value={pageForm.featured_media} onChange={(e) => setPageForm({ ...pageForm, featured_media: e.target.value })}><option value="">No featured media</option>{mediaAssets.filter((m) => m.is_public && m.content_type.startsWith("image/")).map((m) => <option key={m.id} value={m.id}>{m.title}</option>)}</select></label>
            <label>SEO title<input value={pageForm.seo_title} onChange={(e) => setPageForm({ ...pageForm, seo_title: e.target.value })} /></label>
            <label>Meta description<textarea value={pageForm.meta_description} onChange={(e) => setPageForm({ ...pageForm, meta_description: e.target.value })} /></label>
            <label>Open graph title<input value={pageForm.og_title} onChange={(e) => setPageForm({ ...pageForm, og_title: e.target.value })} /></label>
            <label>Open graph description<textarea value={pageForm.og_description} onChange={(e) => setPageForm({ ...pageForm, og_description: e.target.value })} /></label>
            <label>Open graph image URL<input value={pageForm.og_image_url} onChange={(e) => setPageForm({ ...pageForm, og_image_url: e.target.value })} /></label>
          </div>
          <div className="row-actions">
            <button type="button" onClick={() => void savePage()}>{editingPageId ? "Save page" : "Create page"}</button>
            {editingPageId ? <button type="button" className="small-button" onClick={() => { setEditingPageId(null); setPageForm({ slug: "", title: "", body: "", status: "draft", is_public: true, featured_media: "", seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" }); }}>Cancel edit</button> : null}
          </div>
        </Panel>
      ) : null}
      <Panel title="Pages">
        {loading ? <LoadingState /> : (
          <div className="table-wrap"><table className="data-table"><thead><tr><th>Slug</th><th>Title</th><th>Status</th><th>Scheduled</th><th>Public</th><th>Action</th></tr></thead><tbody>
            {pages.map((r) => <tr key={r.id}><td>{r.slug}</td><td>{r.title}</td><td><StatusBadge value={r.status} /></td><td>{r.scheduled_publish_at ? new Date(r.scheduled_publish_at).toLocaleString() : "-"}</td><td>{r.is_public ? "Yes" : "No"}</td><td><div className="row-actions">
              {can(user, "cms", "update") ? <button type="button" className="small-button" aria-label={`Edit page ${r.title}`} onClick={() => editPage(r)}>Edit</button> : null}
              {can(user, "cms", "update") && r.status === "draft" ? <button type="button" className="small-button" aria-label={`Submit for review page ${r.title}`} onClick={() => void submitForReview("pages", r.id)}>Submit for review</button> : null}
              {can(user, "cms", "publish") && r.status === "review" ? <button type="button" className="small-button" aria-label={`Approve page ${r.title}`} onClick={() => void reviewDecision("pages", r.id, "approve")}>Approve</button> : null}
              {can(user, "cms", "publish") && r.status === "review" ? <button type="button" className="small-button" aria-label={`Reject page ${r.title}`} onClick={() => void reviewDecision("pages", r.id, "reject")}>Reject</button> : null}
              {can(user, "cms", "publish") && ["draft", "review", "scheduled"].includes(r.status) ? <button type="button" className="small-button" aria-label={`Schedule page ${r.title}`} onClick={() => openSchedule("pages", r.id, r.title, r.scheduled_publish_at)}>Schedule</button> : null}
              {can(user, "cms", "publish") && r.status === "scheduled" ? <button type="button" className="small-button" aria-label={`Cancel schedule for page ${r.title}`} onClick={() => void cancelSchedule("pages", r.id)}>Cancel schedule</button> : null}
              {can(user, "cms", "publish") && r.status !== "published" ? <button type="button" className="small-button" aria-label={`Publish page ${r.title}`} onClick={() => void publishPage(r.id)}>Publish</button> : null}
              {can(user, "cms", "publish") && r.status === "published" ? <button type="button" className="small-button" aria-label={`Unpublish page ${r.title}`} onClick={() => void changePageStatus(r.id, "unpublish")}>Unpublish</button> : null}
              {can(user, "cms", "publish") && r.status !== "archived" ? <button type="button" className="small-button" aria-label={`Archive page ${r.title}`} onClick={() => void changePageStatus(r.id, "archive")}>Archive</button> : null}
              <button type="button" className="small-button" aria-label={`History for page ${r.title}`} onClick={() => void viewHistory("pages", r.id, r.title)}>History</button>
              <button type="button" className="small-button" aria-label={`Revisions for page ${r.title}`} onClick={() => void viewRevisions("pages", r.id, r.title)}>Revisions</button>
              <button type="button" className="small-button" aria-label={`Preview page ${r.title}`} onClick={() => openPreview("pages", r)}>Preview</button>
              {!can(user, "cms", "publish") ? <span className="muted">-</span> : null}
            </div></td></tr>)}
            {!pages.length ? <tr><td colSpan={6} className="muted">No pages.</td></tr> : null}
          </tbody></table></div>
        )}
      </Panel>

      {can(user, "cms", "create") || (editingPostId && can(user, "cms", "update")) ? (
        <Panel title={editingPostId ? "Edit post" : "Create post"}>
          <div className="form-grid">
            <label>Slug<input value={postForm.slug} onChange={(e) => setPostForm({ ...postForm, slug: e.target.value })} /></label>
            <label>Title<input value={postForm.title} onChange={(e) => setPostForm({ ...postForm, title: e.target.value })} /></label>
            <label>Kind<select value={postForm.kind} onChange={(e) => setPostForm({ ...postForm, kind: e.target.value })}><option value="news">News</option><option value="event">Event</option><option value="notice">Notice</option></select></label>
            <label>Event date<input type="date" value={postForm.event_date} onChange={(e) => setPostForm({ ...postForm, event_date: e.target.value })} /></label>
            <label>Excerpt<textarea value={postForm.excerpt} onChange={(e) => setPostForm({ ...postForm, excerpt: e.target.value })} /></label>
            <label>Body<textarea value={postForm.body} onChange={(e) => setPostForm({ ...postForm, body: e.target.value })} /></label>
            <label>Featured media<select aria-label="Post featured media" value={postForm.featured_media} onChange={(e) => setPostForm({ ...postForm, featured_media: e.target.value })}><option value="">No featured media</option>{mediaAssets.filter((m) => m.is_public && m.content_type.startsWith("image/")).map((m) => <option key={m.id} value={m.id}>{m.title}</option>)}</select></label>
            <label>SEO title<input value={postForm.seo_title} onChange={(e) => setPostForm({ ...postForm, seo_title: e.target.value })} /></label>
            <label>Meta description<textarea value={postForm.meta_description} onChange={(e) => setPostForm({ ...postForm, meta_description: e.target.value })} /></label>
            <label>Open graph title<input value={postForm.og_title} onChange={(e) => setPostForm({ ...postForm, og_title: e.target.value })} /></label>
            <label>Open graph description<textarea value={postForm.og_description} onChange={(e) => setPostForm({ ...postForm, og_description: e.target.value })} /></label>
            <label>Open graph image URL<input value={postForm.og_image_url} onChange={(e) => setPostForm({ ...postForm, og_image_url: e.target.value })} /></label>
          </div>
          <div className="row-actions">
            <button type="button" onClick={() => void savePost()}>{editingPostId ? "Save post" : "Create post"}</button>
            {editingPostId ? <button type="button" className="small-button" onClick={() => { setEditingPostId(null); setPostForm({ slug: "", title: "", excerpt: "", body: "", kind: "news", status: "draft", event_date: "", featured_media: "", seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" }); }}>Cancel edit</button> : null}
          </div>
        </Panel>
      ) : null}
      <Panel title="Posts">
        {loading ? <LoadingState /> : (
          <div className="table-wrap"><table className="data-table"><thead><tr><th>Slug</th><th>Title</th><th>Kind</th><th>Event date</th><th>Status</th><th>Scheduled</th><th>Action</th></tr></thead><tbody>
            {posts.map((r) => <tr key={r.id}><td>{r.slug}</td><td>{r.title}</td><td>{r.kind}</td><td>{r.event_date || "-"}</td><td><StatusBadge value={r.status} /></td><td>{r.scheduled_publish_at ? new Date(r.scheduled_publish_at).toLocaleString() : "-"}</td><td><div className="row-actions">
              {can(user, "cms", "update") ? <button type="button" className="small-button" aria-label={`Edit post ${r.title}`} onClick={() => editPost(r)}>Edit</button> : null}
              {can(user, "cms", "update") && r.status === "draft" ? <button type="button" className="small-button" aria-label={`Submit for review post ${r.title}`} onClick={() => void submitForReview("posts", r.id)}>Submit for review</button> : null}
              {can(user, "cms", "publish") && r.status === "review" ? <button type="button" className="small-button" aria-label={`Approve post ${r.title}`} onClick={() => void reviewDecision("posts", r.id, "approve")}>Approve</button> : null}
              {can(user, "cms", "publish") && r.status === "review" ? <button type="button" className="small-button" aria-label={`Reject post ${r.title}`} onClick={() => void reviewDecision("posts", r.id, "reject")}>Reject</button> : null}
              {can(user, "cms", "publish") && ["draft", "review", "scheduled"].includes(r.status) ? <button type="button" className="small-button" aria-label={`Schedule post ${r.title}`} onClick={() => openSchedule("posts", r.id, r.title, r.scheduled_publish_at)}>Schedule</button> : null}
              {can(user, "cms", "publish") && r.status === "scheduled" ? <button type="button" className="small-button" aria-label={`Cancel schedule for post ${r.title}`} onClick={() => void cancelSchedule("posts", r.id)}>Cancel schedule</button> : null}
              {can(user, "cms", "publish") && r.status !== "published" ? <button type="button" className="small-button" aria-label={`Publish post ${r.title}`} onClick={() => void publishPost(r.id)}>Publish</button> : null}
              {can(user, "cms", "publish") && r.status === "published" ? <button type="button" className="small-button" aria-label={`Unpublish post ${r.title}`} onClick={() => void changePostStatus(r.id, "unpublish")}>Unpublish</button> : null}
              {can(user, "cms", "publish") && r.status !== "archived" ? <button type="button" className="small-button" aria-label={`Archive post ${r.title}`} onClick={() => void changePostStatus(r.id, "archive")}>Archive</button> : null}
              <button type="button" className="small-button" aria-label={`History for post ${r.title}`} onClick={() => void viewHistory("posts", r.id, r.title)}>History</button>
              <button type="button" className="small-button" aria-label={`Revisions for post ${r.title}`} onClick={() => void viewRevisions("posts", r.id, r.title)}>Revisions</button>
              <button type="button" className="small-button" aria-label={`Preview post ${r.title}`} onClick={() => openPreview("posts", r)}>Preview</button>
              {!can(user, "cms", "publish") ? <span className="muted">-</span> : null}
            </div></td></tr>)}
            {!posts.length ? <tr><td colSpan={7} className="muted">No posts.</td></tr> : null}
          </tbody></table></div>
        )}
      </Panel>

      {schedule ? (
        <Panel title="Schedule publishing">
          <p className="muted">{schedule.kind === "pages" ? "Page" : "Post"}: {schedule.title}</p>
          <div className="form-grid">
            <label>Publish at<input type="datetime-local" aria-label="Publish at" value={scheduleAt} onChange={(e) => setScheduleAt(e.target.value)} /></label>
          </div>
          <button type="button" onClick={() => void saveSchedule()}>Save schedule</button>
          <button type="button" className="small-button" aria-label="Discard schedule panel" onClick={() => { setSchedule(null); setScheduleAt(""); }}>Discard</button>
        </Panel>
      ) : null}

      {preview ? (
        <Panel title="Content preview">
          <p className="muted">{preview.kind === "pages" ? "Page" : "Post"} preview · <StatusBadge value={preview.status} /></p>
          <h3>{preview.title}</h3>
          <p className="muted">/{preview.slug}{preview.itemKind ? ` · ${preview.itemKind}` : ""}{preview.eventDate ? ` · ${preview.eventDate}` : ""}</p>
          <p className="muted">{preview.isPublic === undefined ? "Post visibility follows publication status" : preview.isPublic ? "Public" : "Private"}{preview.scheduledAt ? ` · scheduled ${new Date(preview.scheduledAt).toLocaleString()}` : ""}</p>
          {preview.excerpt ? <p>{preview.excerpt}</p> : null}
          <p>{preview.body}</p>
          <div className="muted small">
            <p>SEO title: {preview.seoTitle || "-"}</p>
            <p>Meta description: {preview.metaDescription || "-"}</p>
            <p>Open graph title: {preview.ogTitle || "-"}</p>
            <p>Open graph description: {preview.ogDescription || "-"}</p>
            <p>Open graph image URL: {preview.ogImageUrl || "-"}</p>
          </div>
          <button type="button" className="small-button" aria-label="Close preview" onClick={() => setPreview(null)}>Close preview</button>
        </Panel>
      ) : null}

      {history ? (
        <Panel title="Lifecycle history">
          <p className="muted">{history.kind === "pages" ? "Page" : "Post"}: {history.title}</p>
          {history.entries.length ? (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>When</th><th>Action</th><th>Actor</th><th>Change</th><th>Reason</th></tr></thead><tbody>
              {history.entries.map((entry) => <tr key={entry.id}><td>{new Date(entry.created_at).toLocaleString()}</td><td>{entry.action}</td><td>{entry.actor_email || "-"}</td><td>{entry.change_summary?.from_status ? `${entry.change_summary.from_status} → ${entry.change_summary.to_status}` : "-"}</td><td>{entry.reason || "-"}</td></tr>)}
            </tbody></table></div>
          ) : <p className="muted">No lifecycle events.</p>}
        </Panel>
      ) : null}

      {revisions ? (
        <Panel title="Content revisions">
          <p className="muted">{revisions.kind === "pages" ? "Page" : "Post"}: {revisions.title}</p>
          {revisions.entries.length ? (
            <>
              <div className="form-grid">
                <label>Compare from<select aria-label="Compare from revision" value={compareLeft} onChange={(e) => setCompareLeft(e.target.value)}>{revisions.entries.map((entry) => <option key={entry.id} value={entry.id}>v{entry.version} - {new Date(entry.created_at).toLocaleString()}</option>)}</select></label>
                <label>Compare to<select aria-label="Compare to revision" value={compareRight} onChange={(e) => setCompareRight(e.target.value)}>{revisions.entries.map((entry) => <option key={entry.id} value={entry.id}>v{entry.version} - {new Date(entry.created_at).toLocaleString()}</option>)}</select></label>
              </div>
              {(() => {
                const left = revisions.entries.find((entry) => entry.id === compareLeft);
                const right = revisions.entries.find((entry) => entry.id === compareRight);
                if (!left || !right) return null;
                const fields = ["title", "slug", "status", "body", "excerpt", "kind", "event_date", "published_at", "is_public"] as const;
                const changed = fields.filter((field) => JSON.stringify(left.snapshot[field] ?? null) !== JSON.stringify(right.snapshot[field] ?? null));
                return changed.length ? (
                  <div className="table-wrap"><table className="data-table"><thead><tr><th>Field</th><th>v{left.version}</th><th>v{right.version}</th></tr></thead><tbody>
                    {changed.map((field) => <tr key={field}><td>{field}</td><td>{String(left.snapshot[field] ?? "-")}</td><td>{String(right.snapshot[field] ?? "-")}</td></tr>)}
                  </tbody></table></div>
                ) : <p className="muted">No differences between selected revisions.</p>;
              })()}
              <div className="table-wrap"><table className="data-table"><thead><tr><th>Version</th><th>When</th><th>Status</th><th>Title</th><th>Slug</th><th>Snapshot</th><th>Actor</th><th>Action</th></tr></thead><tbody>
                {revisions.entries.map((entry) => <tr key={entry.id}><td>v{entry.version}</td><td>{new Date(entry.created_at).toLocaleString()}</td><td><StatusBadge value={entry.snapshot.status} /></td><td>{entry.snapshot.title}</td><td>{entry.snapshot.slug}</td><td>{entry.snapshot.body || entry.snapshot.excerpt || "-"}</td><td>{entry.created_by_email || "-"}</td><td>{can(user, "cms", "update") ? <button type="button" className="small-button" aria-label={`Restore ${revisions.kind === "pages" ? "page" : "post"} ${revisions.title} version ${entry.version}`} onClick={() => void restoreRevision(revisions.kind, revisions.id, entry.id, entry.version)}>Restore</button> : <span className="muted">-</span>}</td></tr>)}
              </tbody></table></div>
            </>
          ) : <p className="muted">No content revisions.</p>}
        </Panel>
      ) : null}

      {can(user, "cms", "create") || (editingMenuId && can(user, "cms", "update")) ? (
        <Panel title={editingMenuId ? "Edit menu item" : "Create menu item"}>
          <div className="form-grid">
            <label>Label<input value={menuForm.label} onChange={(e) => setMenuForm({ ...menuForm, label: e.target.value })} /></label>
            <label>URL<input value={menuForm.url} onChange={(e) => setMenuForm({ ...menuForm, url: e.target.value })} /></label>
            <label>Order<input type="number" value={menuForm.order} onChange={(e) => setMenuForm({ ...menuForm, order: e.target.value })} /></label>
            <label>Public<input type="checkbox" checked={menuForm.is_public} onChange={(e) => setMenuForm({ ...menuForm, is_public: e.target.checked })} /></label>
            <label>Active<input type="checkbox" checked={menuForm.is_active} onChange={(e) => setMenuForm({ ...menuForm, is_active: e.target.checked })} /></label>
          </div>
          <div className="row-actions">
            <button type="button" onClick={() => void saveMenuItem()}>{editingMenuId ? "Save menu item" : "Create menu item"}</button>
            {editingMenuId ? <button type="button" className="small-button" onClick={() => { setEditingMenuId(null); setMenuForm({ label: "", url: "", order: "0", is_public: true, is_active: true }); }}>Cancel edit</button> : null}
          </div>
        </Panel>
      ) : null}
      <Panel title="Menu items">
        {loading ? <LoadingState /> : (
          <div className="table-wrap"><table className="data-table"><thead><tr><th>Label</th><th>URL</th><th>Order</th><th>Public</th><th>Active</th><th>Action</th></tr></thead><tbody>
            {menuItems.map((r) => <tr key={r.id}><td>{r.label}</td><td>{r.url}</td><td>{r.order}</td><td>{r.is_public ? "Yes" : "No"}</td><td>{r.is_active ? "Yes" : "No"}</td><td><div className="row-actions">{can(user, "cms", "update") ? <button type="button" className="small-button" aria-label={`Edit menu item ${r.label}`} onClick={() => editMenuItem(r)}>Edit</button> : null}{can(user, "cms", "publish") ? <button type="button" className="small-button" aria-label={`Delete menu item ${r.label}`} onClick={() => void deleteMenuItem(r.id)}>Delete</button> : null}{!can(user, "cms", "update") && !can(user, "cms", "publish") ? <span className="muted">-</span> : null}</div></td></tr>)}
            {!menuItems.length ? <tr><td colSpan={6} className="muted">No menu items.</td></tr> : null}
          </tbody></table></div>
        )}
      </Panel>

      {can(user, "cms", "create") || (editingHomeSectionId && can(user, "cms", "update")) ? (
        <Panel title={editingHomeSectionId ? "Edit homepage section" : "Create homepage section"}>
          <div className="form-grid">
            <label>Title<input value={homeSectionForm.title} onChange={(e) => setHomeSectionForm({ ...homeSectionForm, title: e.target.value })} /></label>
            <label>Body<textarea value={homeSectionForm.body} onChange={(e) => setHomeSectionForm({ ...homeSectionForm, body: e.target.value })} /></label>
            <label>Link label<input value={homeSectionForm.link_label} onChange={(e) => setHomeSectionForm({ ...homeSectionForm, link_label: e.target.value })} /></label>
            <label>Link URL<input value={homeSectionForm.link_url} onChange={(e) => setHomeSectionForm({ ...homeSectionForm, link_url: e.target.value })} /></label>
            <label>Order<input type="number" value={homeSectionForm.order} onChange={(e) => setHomeSectionForm({ ...homeSectionForm, order: e.target.value })} /></label>
            <label>Public<input type="checkbox" checked={homeSectionForm.is_public} onChange={(e) => setHomeSectionForm({ ...homeSectionForm, is_public: e.target.checked })} /></label>
            <label>Active<input type="checkbox" checked={homeSectionForm.is_active} onChange={(e) => setHomeSectionForm({ ...homeSectionForm, is_active: e.target.checked })} /></label>
          </div>
          <div className="row-actions">
            <button type="button" onClick={() => void saveHomeSection()}>{editingHomeSectionId ? "Save homepage section" : "Create homepage section"}</button>
            {editingHomeSectionId ? <button type="button" className="small-button" onClick={() => { setEditingHomeSectionId(null); setHomeSectionForm({ title: "", body: "", link_label: "", link_url: "", order: "0", is_public: true, is_active: true }); }}>Cancel edit</button> : null}
          </div>
        </Panel>
      ) : null}
      <Panel title="Homepage sections">
        {loading ? <LoadingState /> : (
          <div className="table-wrap"><table className="data-table"><thead><tr><th>Title</th><th>Order</th><th>Public</th><th>Active</th><th>Action</th></tr></thead><tbody>
            {homeSections.map((r) => <tr key={r.id}><td>{r.title}</td><td>{r.order}</td><td>{r.is_public ? "Yes" : "No"}</td><td>{r.is_active ? "Yes" : "No"}</td><td><div className="row-actions">{can(user, "cms", "update") ? <button type="button" className="small-button" aria-label={`Edit homepage section ${r.title}`} onClick={() => editHomeSection(r)}>Edit</button> : null}{can(user, "cms", "publish") ? <button type="button" className="small-button" aria-label={`Delete homepage section ${r.title}`} onClick={() => void deleteHomeSection(r.id)}>Delete</button> : null}{!can(user, "cms", "update") && !can(user, "cms", "publish") ? <span className="muted">-</span> : null}</div></td></tr>)}
            {!homeSections.length ? <tr><td colSpan={5} className="muted">No homepage sections.</td></tr> : null}
          </tbody></table></div>
        )}
      </Panel>

      {can(user, "cms", "create") || (editingRedirectId && can(user, "cms", "update")) ? (
        <Panel title={editingRedirectId ? "Edit redirect" : "Create redirect"}>
          <div className="form-grid">
            <label>From path<input value={redirectForm.from_path} onChange={(e) => setRedirectForm({ ...redirectForm, from_path: e.target.value })} placeholder="/old-page" /></label>
            <label>To path<input value={redirectForm.to_path} onChange={(e) => setRedirectForm({ ...redirectForm, to_path: e.target.value })} placeholder="/new-page" /></label>
            <label>Permanent<input type="checkbox" checked={redirectForm.is_permanent} onChange={(e) => setRedirectForm({ ...redirectForm, is_permanent: e.target.checked })} /></label>
          </div>
          <div className="row-actions">
            <button type="button" onClick={() => void saveRedirect()}>{editingRedirectId ? "Save redirect" : "Create redirect"}</button>
            {editingRedirectId ? <button type="button" className="small-button" onClick={() => { setEditingRedirectId(null); setRedirectForm({ from_path: "", to_path: "", is_permanent: true }); }}>Cancel edit</button> : null}
          </div>
        </Panel>
      ) : null}
      <Panel title="Redirects">
        {loading ? <LoadingState /> : (
          <div className="table-wrap"><table className="data-table"><thead><tr><th>From</th><th>To</th><th>Type</th><th>Action</th></tr></thead><tbody>
            {redirects.map((r) => <tr key={r.id}><td>{r.from_path}</td><td>{r.to_path}</td><td>{r.is_permanent ? "Permanent" : "Temporary"}</td><td><div className="row-actions">{can(user, "cms", "update") ? <button type="button" className="small-button" aria-label={`Edit redirect ${r.from_path}`} onClick={() => editRedirect(r)}>Edit</button> : null}{can(user, "cms", "publish") ? <button type="button" className="small-button" aria-label={`Delete redirect ${r.from_path}`} onClick={() => void deleteRedirect(r.id)}>Delete</button> : null}{!can(user, "cms", "update") && !can(user, "cms", "publish") ? <span className="muted">-</span> : null}</div></td></tr>)}
            {!redirects.length ? <tr><td colSpan={4} className="muted">No redirects.</td></tr> : null}
          </tbody></table></div>
        )}
      </Panel>

      {can(user, "cms", "create") || (editingMediaId && can(user, "cms", "update")) ? (
        <Panel title={editingMediaId ? "Edit media details" : "Upload media"}>
          <div className="form-grid">
            <label>Title<input value={mediaTitle} aria-label="Media title" onChange={(e) => setMediaTitle(e.target.value)} placeholder="Optional display title" /></label>
            <label>Media alt text<input value={mediaAltText} aria-label="Media alt text" onChange={(e) => setMediaAltText(e.target.value)} placeholder="Describe the image for public viewers" /></label>
            <label>Public media<input type="checkbox" aria-label="Public media" checked={mediaIsPublic} onChange={(e) => setMediaIsPublic(e.target.checked)} /></label>
            {!editingMediaId ? <label>File<input ref={mediaFileInput} type="file" aria-label="Media file" onChange={(e) => setMediaFile(e.target.files?.[0] || null)} /></label> : null}
          </div>
          <div className="row-actions">
            <button type="button" onClick={() => void saveMedia()}>{editingMediaId ? "Save media" : "Upload media"}</button>
            {editingMediaId ? <button type="button" className="small-button" onClick={() => resetMediaForm()}>Cancel media edit</button> : null}
          </div>
        </Panel>
      ) : null}
      <Panel title="Media library">
        {loading ? <LoadingState /> : (
          <div className="table-wrap"><table className="data-table"><thead><tr><th>Title</th><th>File</th><th>Type</th><th>Size</th><th>Public</th><th>Uploaded</th><th>Action</th></tr></thead><tbody>
            {mediaAssets.map((r) => <tr key={r.id}><td>{r.title}</td><td>{r.original_name}</td><td>{r.content_type}</td><td>{formatMediaSize(r.size)}</td><td>{r.is_public ? "Yes" : "No"}</td><td>{new Date(r.created_at).toLocaleString()}</td><td><div className="row-actions">{can(user, "cms", "update") ? <button type="button" className="small-button" aria-label={`Edit media ${r.title}`} onClick={() => editMedia(r)}>Edit</button> : null}{can(user, "cms", "publish") ? <button type="button" className="small-button" aria-label={`Delete media ${r.title}`} onClick={() => void deleteMedia(r.id)}>Delete</button> : null}{!can(user, "cms", "update") && !can(user, "cms", "publish") ? <span className="muted">-</span> : null}</div></td></tr>)}
            {!mediaAssets.length ? <tr><td colSpan={7} className="muted">No media assets.</td></tr> : null}
          </tbody></table></div>
        )}
      </Panel>
    </div>
  );
}
