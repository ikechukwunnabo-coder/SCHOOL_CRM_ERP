import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ADMIN_USER, PARENT_USER, STUDENT_USER, TEACHER_USER, renderApp } from "./fixtures";

const ROUTES = [
  ["/academics/calendar", "Academic calendar"],
  ["/academics/timetable", "Timetable"],
  ["/teaching/workload", "Teacher workload"],
  ["/attendance/students", "Student attendance"],
  ["/attendance/teachers", "Teacher attendance"],
  ["/examinations/results", "Results workflow"],
  ["/examinations/report-cards", "Report cards"],
  ["/transcripts", "Transcripts"],
  ["/lms/materials", "Learning materials & assignments"],
  ["/cms/pages", "CMS"],
] as const;

describe("authenticated routes", () => {
  it("redirects anonymous visitors to login", async () => {
    renderApp({ route: "/examinations/results", user: null });
    expect(await screen.findByRole("heading", { name: "School CRM & ERP" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Results workflow" })).not.toBeInTheDocument();
  });

  it.each(ROUTES)("renders %s for an authorized user", async (route, heading) => {
    renderApp({ route, user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: heading, level: 2 })).toBeInTheDocument();
  });

  it("blocks a module the user role cannot view", async () => {
    renderApp({ route: "/transcripts", user: TEACHER_USER });
    expect(await screen.findByRole("heading", { name: "Not available" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Transcripts" })).not.toBeInTheDocument();
  });

  it("renders the parent portal for a guardian", async () => {
    renderApp({ route: "/portal/parent", user: PARENT_USER });
    expect(await screen.findByRole("heading", { name: "Parent portal" })).toBeInTheDocument();
    expect(await screen.findByText("Grace Hopper")).toBeInTheDocument();
  });

  it("renders the student portal for a student", async () => {
    renderApp({ route: "/portal/student", user: STUDENT_USER });
    expect(await screen.findByRole("heading", { name: "Student portal" })).toBeInTheDocument();
    expect(await screen.findByText("RC-STU-1")).toBeInTheDocument();
    expect(await screen.findByText("Bring textbooks")).toBeInTheDocument();
    expect(await screen.findByText("Chapter 1 discussion")).toBeInTheDocument();
    expect(await screen.findByText("Fractions quiz")).toBeInTheDocument();
    expect(await screen.findByText("Fractions handout")).toBeInTheDocument();
  });

  it("shows scoped discussion posts, posts staff replies, and reviews quiz scores on the LMS page", async () => {
    const { fetchMock } = renderApp({ route: "/lms/materials", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "Learning materials & assignments", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "View posts" }));
    expect(await screen.findByText("I used equivalent fractions.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/discussions/discussion-1/posts/"),
      expect.objectContaining({ credentials: "include" }),
    );
    await user.type(await screen.findByLabelText("Reply"), "Teacher guidance");
    await user.click(screen.getByRole("button", { name: "Post reply" }));
    expect(await screen.findByText("Reply posted.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/discussions/discussion-1/reply/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ body: "Teacher guidance" }),
      }),
    );
    await user.click(await screen.findByRole("button", { name: "Hide post by Alan Turing" }));
    expect(await screen.findByText("Post hidden.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/discussions/discussion-1/posts/post-1/moderate/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ hidden: true }),
      }),
    );
    await user.click(await screen.findByRole("button", { name: "Review score for Grace Hopper" }));
    const revisedScore = await screen.findByLabelText("Revised score");
    await user.clear(revisedScore);
    await user.type(revisedScore, "1");
    await user.click(screen.getByRole("button", { name: "Save quiz score" }));
    expect(await screen.findByText("Quiz score saved.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/quiz-attempts/attempt-1/review/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ score: 1 }),
      }),
    );
  });

  it("shows CMS event-date controls for editors", async () => {
    renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    expect(await screen.findByLabelText("Event date")).toBeInTheDocument();
    expect(await screen.findByRole("columnheader", { name: "Event date" })).toBeInTheDocument();
  }, 15000);

  it("previews CMS pages and posts for viewers", async () => {
    renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Preview page Welcome" }));
    expect(await screen.findByRole("heading", { name: "Content preview" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Welcome", level: 3 })).toBeInTheDocument();
    expect(screen.getByText("Published school information.")).toBeInTheDocument();
    expect(screen.getByText("SEO title: Welcome | School")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Close preview" }));
    expect(screen.queryByRole("heading", { name: "Content preview" })).not.toBeInTheDocument();

    await user.click(await screen.findByRole("button", { name: "Preview post Term begins" }));
    expect(await screen.findByRole("heading", { name: "Term begins", level: 3 })).toBeInTheDocument();
    expect(screen.getByText("Resumption details")).toBeInTheDocument();
    expect(screen.getByText("School resumes Monday.")).toBeInTheDocument();
  });

  it("manages CMS SEO fields and redirects for admins", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER, responses: {
      "POST /cms/redirects/": { id: "redirect-2", from_path: "/old", to_path: "/welcome", is_permanent: true },
      "PATCH /cms/redirects/redirect-1/": { id: "redirect-1", from_path: "/old-home", to_path: "/home", is_permanent: true },
      "DELETE /cms/redirects/redirect-1/": null,
    } });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    expect((await screen.findAllByLabelText("SEO title")).length).toBeGreaterThan(0);
    await user.type(screen.getByLabelText("From path"), "/old");
    await user.type(screen.getByLabelText("To path"), "/welcome");
    await user.click(screen.getByRole("button", { name: "Create redirect" }));
    expect(await screen.findByText("Redirect created.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/redirects/"),
      expect.objectContaining({ method: "POST", body: JSON.stringify({ from_path: "/old", to_path: "/welcome", is_permanent: true }) }),
    );
    await user.click(await screen.findByRole("button", { name: "Edit redirect /old-home" }));
    const toPath = screen.getByLabelText("To path");
    await user.clear(toPath);
    await user.type(toPath, "/home");
    await user.click(screen.getByRole("button", { name: "Save redirect" }));
    expect(await screen.findByText("Redirect updated.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/redirects/redirect-1/"),
      expect.objectContaining({ method: "PATCH" }),
    );
    await user.click(await screen.findByRole("button", { name: "Delete redirect /old-home" }));
    expect(await screen.findByText("Redirect deleted.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/redirects/redirect-1/"),
      expect.objectContaining({ method: "DELETE" }),
    );
  });

    it("edits CMS pages and posts for admins", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER, responses: {
      "PATCH /cms/pages/page-1/": { id: "page-1" },
      "PATCH /cms/posts/post-1/": { id: "post-1" },
    } });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    await screen.findByText("welcome");

    await userEvent.click(screen.getByRole("button", { name: "Edit page Welcome" }));
    expect(screen.getByLabelText("Page featured media")).toHaveValue("media-image");
    const pageTitle = screen.getAllByLabelText("Title")[0];
    await userEvent.clear(pageTitle);
    await userEvent.type(pageTitle, "Welcome Updated");
    await userEvent.click(screen.getByRole("button", { name: "Save page" }));
    expect(await screen.findByText("Page updated.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-1/"),
      expect.objectContaining({ method: "PATCH", body: expect.stringContaining('"featured_media":"media-image"') }),
    );

    await userEvent.click(screen.getByRole("button", { name: "Edit post Term begins" }));
    await userEvent.selectOptions(screen.getByLabelText("Post featured media"), "media-image");
    const postTitle = screen.getAllByLabelText("Title")[1];
    await userEvent.clear(postTitle);
    await userEvent.type(postTitle, "Term begins updated");
    await userEvent.click(screen.getByRole("button", { name: "Save post" }));
    expect(await screen.findByText("Post updated.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-1/"),
      expect.objectContaining({ method: "PATCH", body: expect.stringContaining('"featured_media":"media-image"') }),
    );
  });

  it("manages CMS homepage sections for admins", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER, responses: {
      "POST /cms/home-sections/": { id: "home-2", title: "Admissions", body: "Apply now", link_label: "Apply", link_url: "/apply", order: 1, is_public: true, is_active: true },
      "PATCH /cms/home-sections/home-1/": { id: "home-1", title: "Welcome Updated", body: "Hello families", link_label: "Learn more", link_url: "/welcome", order: 0, is_public: true, is_active: true },
      "DELETE /cms/home-sections/home-1/": null,
    } });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    expect(await screen.findByText("Homepage sections")).toBeInTheDocument();
    const user = userEvent.setup();
    await user.type(screen.getAllByLabelText("Title")[2], "Admissions");
    await user.type(screen.getAllByLabelText("Body")[2], "Apply now");
    await user.click(screen.getByRole("button", { name: "Create homepage section" }));
    expect(await screen.findByText("Homepage section created.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/home-sections/"),
      expect.objectContaining({ method: "POST" }),
    );
    await user.click(await screen.findByRole("button", { name: "Edit homepage section Welcome" }));
    const title = screen.getAllByLabelText("Title")[2];
    await user.clear(title);
    await user.type(title, "Welcome Updated");
    await user.click(screen.getByRole("button", { name: "Save homepage section" }));
    expect(await screen.findByText("Homepage section updated.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/home-sections/home-1/"),
      expect.objectContaining({ method: "PATCH" }),
    );
    await user.click(await screen.findByRole("button", { name: "Delete homepage section Welcome" }));
    expect(await screen.findByText("Homepage section deleted.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/home-sections/home-1/"),
      expect.objectContaining({ method: "DELETE" }),
    );
  });

  it("edits and deletes CMS menu items for admins", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER, responses: {
      "PATCH /cms/menu-items/menu-1/": { id: "menu-1", label: "Home Updated", url: "/", order: 1, is_public: true, is_active: true },
      "DELETE /cms/menu-items/menu-1/": null,
    } });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    await screen.findByRole("button", { name: "Edit menu item Home" });

    await userEvent.click(screen.getByRole("button", { name: "Edit menu item Home" }));
    const label = screen.getByLabelText("Label");
    await userEvent.clear(label);
    await userEvent.type(label, "Home Updated");
    await userEvent.click(screen.getByRole("button", { name: "Save menu item" }));
    await screen.findByText("Menu item updated.");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/menu-items/menu-1/"),
      expect.objectContaining({ method: "PATCH", credentials: "include" }),
    );

    await userEvent.click(screen.getByRole("button", { name: "Delete menu item Home" }));
    await screen.findByText("Menu item deleted.");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/menu-items/menu-1/"),
      expect.objectContaining({ method: "DELETE", credentials: "include" }),
    );
  });

  it("uploads, makes public, edits, and deletes CMS media for admins", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER, responses: {
      "POST /cms/media/": { id: "media-2", title: "Bulletin", original_name: "bulletin.pdf", content_type: "application/pdf", size: 512, is_public: true, alt_text: "Bulletin", created_at: "2026-12-17T10:00:00Z" },
      "PATCH /cms/media/media-image/": { id: "media-image", title: "Campus photo", original_name: "campus.png", content_type: "image/png", size: 4096, is_public: true, alt_text: "School gate", created_at: "2026-12-17T10:00:00Z" },
      "DELETE /cms/media/media-1/": null,
    } });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    expect(await screen.findByText("handbook.pdf")).toBeInTheDocument();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Media title"), "Bulletin");
    await user.type(screen.getByLabelText("Media alt text"), "School bulletin");
    await user.click(screen.getByLabelText("Public media"));
    const fileInput = await screen.findByLabelText("Media file");
    await user.upload(fileInput, new File(["%PDF-1.4"], "bulletin.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Upload media" }));
    expect(await screen.findByText("Media uploaded.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/media/"),
      expect.objectContaining({ method: "POST", body: expect.any(FormData) }),
    );

    await user.click(await screen.findByRole("button", { name: "Edit media Campus photo" }));
    const altText = screen.getByLabelText("Media alt text");
    await user.clear(altText);
    await user.type(altText, "School gate");
    await user.click(screen.getByRole("button", { name: "Save media" }));
    expect(await screen.findByText("Media updated.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/media/media-image/"),
      expect.objectContaining({ method: "PATCH" }),
    );

    await user.click(await screen.findByRole("button", { name: "Delete media School handbook" }));
    expect(await screen.findByText("Media deleted.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/media/media-1/"),
      expect.objectContaining({ method: "DELETE" }),
    );
  });

  it("unpublishes and archives CMS content for publishers", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Unpublish page Welcome" }));
    expect(await screen.findByText("Page unpublished.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-1/unpublish/"),
      expect.objectContaining({ method: "POST" }),
    );
    await user.click(await screen.findByRole("button", { name: "Archive post Founders Day" }));
    expect(await screen.findByText("Post archived.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-2/archive/"),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("submits CMS pages and posts for review", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Submit for review page Policies" }));
    expect(await screen.findByText("Page submitted for review.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-2/submit_for_review/"),
      expect.objectContaining({ method: "POST" }),
    );
    await user.click(await screen.findByRole("button", { name: "Submit for review post Term begins" }));
    expect(await screen.findByText("Post submitted for review.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-1/submit_for_review/"),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("approves and rejects CMS content under review", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Approve page Handbook" }));
    expect(await screen.findByText("Page approved.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-3/approve/"),
      expect.objectContaining({ method: "POST" }),
    );
    await user.click(await screen.findByRole("button", { name: "Reject post Exam timetable" }));
    expect(await screen.findByText("Post returned to draft.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-3/reject/"),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("schedules and cancels CMS publishing for pages and posts", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Schedule page Handbook" }));
    expect(await screen.findByRole("heading", { name: "Schedule publishing" })).toBeInTheDocument();
    fireEvent.change(await screen.findByLabelText("Publish at"), { target: { value: "2026-12-20T10:00" } });
    await user.click(screen.getByRole("button", { name: "Save schedule" }));
    expect(await screen.findByText("Page scheduled.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-3/schedule/"),
      expect.objectContaining({ method: "POST" }),
    );

    await user.click(await screen.findByRole("button", { name: "Schedule post Exam timetable" }));
    fireEvent.change(screen.getByLabelText("Publish at"), { target: { value: "2026-12-21T10:00" } });
    await user.click(screen.getByRole("button", { name: "Save schedule" }));
    expect(await screen.findByText("Post scheduled.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-3/schedule/"),
      expect.objectContaining({ method: "POST" }),
    );

    await user.click(await screen.findByRole("button", { name: "Cancel schedule for page Newsletter" }));
    expect(await screen.findByText("Page schedule cancelled.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-4/cancel_schedule/"),
      expect.objectContaining({ method: "POST" }),
    );
    await user.click(await screen.findByRole("button", { name: "Cancel schedule for post Open day" }));
    expect(await screen.findByText("Post schedule cancelled.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-4/cancel_schedule/"),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("shows CMS lifecycle history for pages and posts", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "History for page Handbook" }));
    expect(await screen.findByRole("heading", { name: "Lifecycle history" })).toBeInTheDocument();
    expect(await screen.findByText("cms.page.approved")).toBeInTheDocument();
    expect(await screen.findByText("review → published")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-3/history/"),
      expect.objectContaining({ credentials: "include" }),
    );
    await user.click(await screen.findByRole("button", { name: "History for post Exam timetable" }));
    expect(await screen.findByText("cms.post.rejected")).toBeInTheDocument();
    expect(await screen.findByText("Needs correction")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-3/history/"),
      expect.objectContaining({ credentials: "include" }),
    );
  });

  it("shows CMS content revisions for pages and posts", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Revisions for page Handbook" }));
    expect(await screen.findByRole("heading", { name: "Content revisions" })).toBeInTheDocument();
    expect((await screen.findAllByText("v2")).length).toBeGreaterThan(0);
    expect((await screen.findAllByText("Updated body")).length).toBeGreaterThan(0);
    expect(screen.getByLabelText("Compare from revision")).toBeInTheDocument();
    expect(screen.getByLabelText("Compare to revision")).toBeInTheDocument();
    expect(await screen.findByText("status")).toBeInTheDocument();
    expect(screen.getAllByText("published").length).toBeGreaterThan(0);
    expect(screen.getAllByText("draft").length).toBeGreaterThan(0);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-3/revisions/"),
      expect.objectContaining({ credentials: "include" }),
    );
    await user.click(await screen.findByRole("button", { name: "Revisions for post Exam timetable" }));
    expect(await screen.findByText("Assessment schedule.")).toBeInTheDocument();
    expect((await screen.findAllByText("review")).length).toBeGreaterThan(0);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/posts/post-3/revisions/"),
      expect.objectContaining({ credentials: "include" }),
    );
  });

  it("restores a CMS page revision from the revisions panel", async () => {
    const { fetchMock } = renderApp({ route: "/cms/pages", user: ADMIN_USER });
    expect(await screen.findByRole("heading", { name: "CMS", level: 2 })).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Revisions for page Handbook" }));
    await user.click(await screen.findByRole("button", { name: "Restore page Handbook version 1" }));
    expect(await screen.findByText("Page restored to v1.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/cms/pages/page-3/revisions/revision-page-1/restore/"),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("renders published public CMS news, events, announcements, and homepage sections", async () => {
    renderApp({ route: "/public/site", user: null });
    expect(await screen.findByRole("heading", { name: "Public website", level: 2 })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "News" })).toBeInTheDocument();
    expect(await screen.findByText("Term begins")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Events" })).toBeInTheDocument();
    const eventsPanel = screen.getByRole("heading", { name: "Events" }).closest("section") as HTMLElement;
    expect(within(eventsPanel).getByRole("heading", { name: "Founders Day" })).toBeInTheDocument();
    expect(within(eventsPanel).getByText(/Event - 2026-12-01/)).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Announcements" })).toBeInTheDocument();
    expect(await screen.findByText("PTA meeting")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Homepage sections" })).toBeInTheDocument();
    expect(await screen.findByText("Hello families")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Learn more" })).toHaveAttribute("href", "/public/site?path=%2Fwelcome");
    expect(await screen.findByRole("heading", { name: "Gallery" })).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: "School front gate" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Documents" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "School policies" })).toHaveAttribute("download");
    expect(await screen.findByRole("img", { name: "Featured campus banner" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Calendar" })).toBeInTheDocument();
    const calendar = await screen.findByRole("table", { name: "Event calendar" });
    expect(within(calendar).getByText("December 2026")).toBeInTheDocument();
    expect(within(calendar).getByRole("link", { name: "Founders Day" })).toHaveAttribute("href", "#event-founders-day");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Next month" }));
    expect(within(calendar).getByText("January 2027")).toBeInTheDocument();
    expect(within(calendar).getByRole("link", { name: "Sports Day" })).toHaveAttribute("href", "#event-sports-day");
    await user.click(screen.getByRole("button", { name: "Previous month" }));
    await user.click(screen.getByRole("button", { name: "Previous month" }));
    expect(within(calendar).getByText("November 2026")).toBeInTheDocument();
    expect(screen.getByText("No events scheduled for November 2026.")).toBeInTheDocument();
  });

  it("renders the public events page", async () => {
    renderApp({ route: "/public/events?institution=inst-1", user: null });
    expect(await screen.findByRole("heading", { name: "Public events", level: 2 })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Calendar" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Events" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Gallery" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Documents" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Pages" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "News" })).not.toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Public site home" })).toHaveAttribute("href", "/public/site?institution=inst-1");
    expect(await screen.findByRole("link", { name: "Gallery" })).toHaveAttribute("href", "/public/gallery?institution=inst-1");
  });

  it("renders the public gallery page", async () => {
    renderApp({ route: "/public/gallery?institution=inst-1", user: null });
    expect(await screen.findByRole("heading", { name: "Public gallery", level: 2 })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Gallery" })).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: "School front gate" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Documents" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "School policies" })).toHaveAttribute("download");
    expect(screen.queryByRole("heading", { name: "Calendar" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Events" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "News" })).not.toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Public site home" })).toHaveAttribute("href", "/public/site?institution=inst-1");
    expect(await screen.findByRole("link", { name: "Events calendar" })).toHaveAttribute("href", "/public/events?institution=inst-1");
  });

  it("exposes public sitemap and RSS discovery links", async () => {
    renderApp({ route: "/public/site?institution=inst-1", user: null });
    expect(await screen.findByRole("heading", { name: "Public website", level: 2 })).toBeInTheDocument();
    expect(document.head.querySelector('link[rel="sitemap"]')?.getAttribute("href")).toContain("/api/v1/cms/public/sitemap/?institution=inst-1");
    expect(document.head.querySelector('link[rel="alternate"][type="application/rss+xml"]')?.getAttribute("href")).toContain("/api/v1/cms/public/feed/?institution=inst-1");
    const sitemapLink = await screen.findByRole("link", { name: "Sitemap (XML)" });
    const feedLink = await screen.findByRole("link", { name: "RSS feed" });
    const eventsLink = await screen.findByRole("link", { name: "Events calendar" });
    const galleryLink = await screen.findByRole("link", { name: "Gallery" });
    expect(sitemapLink.getAttribute("href")).toContain("/api/v1/cms/public/sitemap/?institution=inst-1");
    expect(feedLink.getAttribute("href")).toContain("/api/v1/cms/public/feed/?institution=inst-1");
    expect(eventsLink).toHaveAttribute("href", "/public/events?institution=inst-1");
    expect(galleryLink).toHaveAttribute("href", "/public/gallery?institution=inst-1");
  });

  it("renders the teacher portal and its scoped LMS actions", async () => {
    const { fetchMock } = renderApp({ route: "/portal/teacher", user: TEACHER_USER });
    expect(await screen.findByRole("heading", { name: "Teacher portal", level: 2 })).toBeInTheDocument();
    expect(await screen.findByText("Grace Hopper")).toBeInTheDocument();
    expect(await screen.findByText("Fractions handout")).toBeInTheDocument();
    expect(await screen.findByText("Quiz reminder")).toBeInTheDocument();
    expect(await screen.findByText("Fractions quiz")).toBeInTheDocument();
    expect(await screen.findByText("Alan Turing")).toBeInTheDocument();
    expect(await screen.findByText("My answers")).toBeInTheDocument();
    expect(await screen.findByText("Katherine Johnson")).toBeInTheDocument();
    expect(await screen.findByText("Fractions check")).toBeInTheDocument();
    const user = userEvent.setup();
    const anchorClick = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    await user.click(await screen.findByRole("button", { name: "Download Fractions handout" }));
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/materials/material-1/download/"),
      expect.objectContaining({ credentials: "include" }),
    );
    expect(anchorClick).toHaveBeenCalled();
    await user.click(await screen.findByRole("button", { name: "View posts" }));
    expect(await screen.findByText("I used equivalent fractions.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/discussions/discussion-1/posts/"),
      expect.objectContaining({ credentials: "include" }),
    );
    await user.type(await screen.findByLabelText("Reply"), "Teacher guidance");
    await user.click(screen.getByRole("button", { name: "Post reply" }));
    expect(await screen.findByText("Reply posted.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/discussions/discussion-1/reply/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ body: "Teacher guidance" }),
      }),
    );
    await user.click(await screen.findByRole("button", { name: "Hide post by Alan Turing" }));
    expect(await screen.findByText("Post hidden.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/discussions/discussion-1/posts/post-1/moderate/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ hidden: true }),
      }),
    );
    await user.click(await screen.findByRole("button", { name: "Review score for Katherine Johnson" }));
    const revisedScore = await screen.findByLabelText("Revised score");
    await user.clear(revisedScore);
    await user.type(revisedScore, "1");
    await user.click(screen.getByRole("button", { name: "Save quiz score" }));
    expect(await screen.findByText("Quiz score saved.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/quiz-attempts/attempt-1/review/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ score: 1 }),
      }),
    );
    await user.click(await screen.findByRole("button", { name: "View answers" }));
    expect(await screen.findByText("What is 2 + 3?")).toBeInTheDocument();
    expect(await screen.findByText(/Correct/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Review" }));
    const score = await screen.findByLabelText("Score");
    await user.clear(score);
    await user.type(score, "19");
    const comment = screen.getByLabelText("Teacher comment");
    await user.clear(comment);
    await user.type(comment, "Good work");
    await user.click(screen.getByRole("button", { name: "Save review" }));
    expect(await screen.findByText("Submission review saved.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/lms/submissions/submission-1/review/"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ status: "graded", score: "19", teacher_comment: "Good work" }),
      }),
    );
  });
  it("renders safe public CMS menu and homepage section links", async () => {
    renderApp({ route: "/public/site?institution=inst-1", responses: {
      "/cms/public/menu/": [
        { label: "School home", url: "/", order: 0 },
        { label: "School events", url: "/public/events", order: 1 },
        { label: "Admissions guide", url: "/admissions", order: 2 },
        { label: "School site", url: "https://example.org", order: 3 },
        { label: "Blocked link", url: "javascript:alert(1)", order: 4 },
      ],
      "/cms/public/home-sections/": [
        { title: "Welcome", body: "Hello families", link_label: "Learn more", link_url: "/welcome", order: 0 },
        { title: "Unsafe section", body: "Blocked", link_label: "Do not click", link_url: "javascript:alert(1)", order: 1 },
      ],
    } });

    expect((await screen.findByRole("link", { name: "School home" })).getAttribute("href")).toBe("/public/site?institution=inst-1");
    expect(screen.getByRole("link", { name: "School events" }).getAttribute("href")).toBe("/public/events?institution=inst-1");
    expect(screen.getByRole("link", { name: "Admissions guide" }).getAttribute("href")).toBe("/public/site?path=%2Fadmissions&institution=inst-1");
    expect(screen.getByRole("link", { name: "School site" }).getAttribute("href")).toBe("https://example.org");
    expect(screen.queryByRole("link", { name: "Blocked link" })).not.toBeInTheDocument();
    expect(screen.getByText("Blocked link")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Learn more" }).getAttribute("href")).toBe("/public/site?path=%2Fwelcome&institution=inst-1");
    expect(screen.queryByRole("link", { name: "Do not click" })).not.toBeInTheDocument();
    expect(screen.getByText("Do not click")).toBeInTheDocument();
  });
});
