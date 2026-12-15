import { Fragment, useState } from "react";
import { apiFetch, apiFetchBlob, saveBlob } from "../api/client";
import { apiPost, shortDate, text, type Entity } from "../api/resources";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/permissions";
import { DataTable } from "../components/DataTable";
import { ErrorBanner, LoadingState, Notice, PageHeading, StatusBadge } from "../components/Feedback";
import { SelectField, TextAreaField, TextField } from "../components/FormControls";
import { Panel } from "../components/Panel";
import { useAction } from "../hooks/useAction";
import { useApiList } from "../hooks/useApiResource";
import { useForm } from "../hooks/useForm";

const MATERIAL_TYPES = [
  { value: "note", label: "Note" },
  { value: "link", label: "External link" },
  { value: "file", label: "Private file" },
];

export function LmsMaterialsPage() {
  const { user } = useAuth();
  const classrooms = useApiList<Entity>("/lms/classrooms/");
  const materials = useApiList<Entity>("/lms/materials/");
  const announcements = useApiList<Entity>("/lms/announcements/");
  const discussions = useApiList<Entity>("/lms/discussions/");
  const quizzes = useApiList<Entity>("/lms/quizzes/");
  const quizQuestions = useApiList<Entity>("/lms/quiz-questions/");
  const quizAttempts = useApiList<Entity>("/lms/quiz-attempts/");
  const assignments = useApiList<Entity>("/lms/assignments/");
  const submissions = useApiList<Entity>("/lms/submissions/");
  const offerings = useApiList<Entity>("/subject-offerings/");
  const subjects = useApiList<Entity>("/subjects/");
  const classLevels = useApiList<Entity>("/class-levels/");
  const action = useAction();
  const moderationAction = useAction();
  const canCreate = can(user, "lms", "create");
  const canPublish = can(user, "lms", "publish");
  const canDownload = can(user, "lms", "download");
  const canReview = can(user, "lms", "update");
  const canReply = can(user, "lms", "update");
  const [file, setFile] = useState<File | null>(null);
  const [downloading, setDownloading] = useState<string | null>(null);
  const [downloadingSubmission, setDownloadingSubmission] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState<Entity | null>(null);
  const [reviewingAttempt, setReviewingAttempt] = useState<Entity | null>(null);
  const [discussionPosts, setDiscussionPosts] = useState<Entity[] | null>(null);
  const [discussionDetail, setDiscussionDetail] = useState<Entity | null>(null);
  const [loadingDiscussion, setLoadingDiscussion] = useState<string | null>(null);
  const [discussionError, setDiscussionError] = useState<string | null>(null);
  const classroomForm = useForm({ offering: "", title: "", description: "" });
  const materialForm = useForm({
    classroom: "",
    title: "",
    materialType: "note",
    description: "",
    content: "",
    externalUrl: "",
  });
  const announcementForm = useForm({ classroom: "", title: "", body: "" });
  const discussionForm = useForm({ classroom: "", title: "", body: "" });
  const quizForm = useForm({
    classroom: "",
    title: "",
    instructions: "",
    availableFrom: "",
    availableUntil: "",
  });
  const questionForm = useForm({
    quiz: "",
    prompt: "",
    points: "1",
    choices: "",
    correctChoice: "1",
  });
  const assignmentForm = useForm({
    classroom: "",
    title: "",
    description: "",
    instructions: "",
    dueAt: "",
    maxScore: "100",
  });
  const reviewForm = useForm({ status: "graded", score: "", teacherComment: "" });
  const quizReviewForm = useForm({ score: "" });
  const replyForm = useForm({ body: "" });

  const lookup = (rows: Entity[], id: unknown, fallback: string) => {
    const match = rows.find((row) => row.id === id);
    return match ? text(match.name, text(match.code, fallback)) : fallback;
  };
  const availabilityLabel = (from: unknown, until: unknown) => {
    const start = shortDate(from);
    const end = shortDate(until);
    if (!start && !end) return "Always open once published";
    return `${start || "Start"} - ${end || "No end"}`;
  };
  const offeringOptions = offerings.data.map((offering) => {
    const subject = lookup(subjects.data, offering.subject, text(offering.subject));
    const level = lookup(classLevels.data, offering.class_level, text(offering.class_level));
    return { value: offering.id, label: `${subject} - ${level}` };
  });
  const classroomOptions = classrooms.data.map((classroom) => ({
    value: classroom.id,
    label: text(classroom.title, `Classroom ${text(classroom.id)}`),
  }));
  const quizOptions = quizzes.data.map((quiz) => ({
    value: quiz.id,
    label: text(quiz.title, `Quiz ${text(quiz.id)}`),
  }));

  const createClassroom = (event: React.FormEvent) => {
    event.preventDefault();
    void action.run(
      () =>
        apiPost<Entity>("/lms/classrooms/", {
          offering: classroomForm.values.offering,
          title: classroomForm.values.title,
          description: classroomForm.values.description,
        }),
      () => {
        classroomForm.reset();
        classrooms.reload();
        return "Classroom created.";
      },
    );
  };

  const createMaterial = (event: React.FormEvent) => {
    event.preventDefault();
    const values = materialForm.values;
    const body = new FormData();
    body.set("classroom", values.classroom);
    body.set("title", values.title);
    body.set("description", values.description);
    body.set("material_type", values.materialType);
    if (values.materialType === "note") body.set("content", values.content);
    if (values.materialType === "link") body.set("external_url", values.externalUrl);
    if (values.materialType === "file" && file) body.set("file", file);
    void action.run(
      () => apiFetch<Entity>("/lms/materials/", { method: "POST", body }),
      () => {
        materialForm.reset();
        setFile(null);
        materials.reload();
        return "Learning material created.";
      },
    );
  };

  const createAnnouncement = (event: React.FormEvent) => {
    event.preventDefault();
    const values = announcementForm.values;
    void action.run(
      () =>
        apiPost<Entity>("/lms/announcements/", {
          classroom: values.classroom,
          title: values.title,
          body: values.body,
        }),
      () => {
        announcementForm.reset();
        announcements.reload();
        return "Announcement created.";
      },
    );
  };

  const createDiscussion = (event: React.FormEvent) => {
    event.preventDefault();
    const values = discussionForm.values;
    void action.run(
      () =>
        apiPost<Entity>("/lms/discussions/", {
          classroom: values.classroom,
          title: values.title,
          body: values.body,
        }),
      () => {
        discussionForm.reset();
        discussions.reload();
        return "Discussion thread created.";
      },
    );
  };

  const createQuiz = (event: React.FormEvent) => {
    event.preventDefault();
    const values = quizForm.values;
    void action.run(
      () =>
        apiPost<Entity>("/lms/quizzes/", {
          classroom: values.classroom,
          title: values.title,
          instructions: values.instructions,
          available_from: values.availableFrom ? new Date(values.availableFrom).toISOString() : null,
          available_until: values.availableUntil ? new Date(values.availableUntil).toISOString() : null,
        }),
      () => {
        quizForm.reset();
        quizzes.reload();
        return "Quiz created.";
      },
    );
  };

  const createQuizQuestion = (event: React.FormEvent) => {
    event.preventDefault();
    const values = questionForm.values;
    const correctIndex = Number(values.correctChoice) - 1;
    const choices = values.choices
      .split("\n")
      .map((choice) => choice.trim())
      .filter(Boolean)
      .map((choice, index) => ({
        text: choice,
        is_correct: index === correctIndex,
      }));
    void action.run(
      () =>
        apiPost<Entity>("/lms/quiz-questions/", {
          quiz: values.quiz,
          prompt: values.prompt,
          points: Number(values.points) || 1,
          choices,
        }),
      () => {
        questionForm.reset();
        quizQuestions.reload();
        quizzes.reload();
        return "Quiz question created.";
      },
    );
  };

  const closeQuiz = (id: string) => {
    void action.run(
      () => apiPost<Entity>(`/lms/quizzes/${id}/close/`),
      () => {
        quizzes.reload();
        return "Quiz closed.";
      },
    );
  };

  const toggleDiscussionPosts = async (row: Entity) => {
    const id = String(row.id);
    if (discussionDetail?.id === id) {
      setDiscussionDetail(null);
      setDiscussionPosts(null);
      return;
    }
    setDiscussionDetail(null);
    setDiscussionPosts(null);
    setDiscussionError(null);
    setLoadingDiscussion(id);
    try {
      const rows = await apiFetch<Entity[]>(`/lms/discussions/${id}/posts/`);
      setDiscussionPosts(rows);
      setDiscussionDetail(row);
    } catch (cause) {
      setDiscussionError(cause instanceof Error ? cause.message : "Could not load discussion posts.");
    } finally {
      setLoadingDiscussion(null);
    }
  };

  const submitQuizReview = (event: React.FormEvent) => {
    event.preventDefault();
    if (!reviewingAttempt) return;
    const attempt = reviewingAttempt;
    void action.run(
      () =>
        apiPost<Entity>(`/lms/quiz-attempts/${attempt.id}/review/`, {
          score: Number(quizReviewForm.values.score),
        }),
      () => {
        setReviewingAttempt(null);
        quizReviewForm.reset();
        quizAttempts.reload();
        return "Quiz score saved.";
      },
    );
  };

  const moderatePost = (thread: Entity, post: Entity) => {
    const hidden = !post.is_hidden;
    void moderationAction.run(
      async () => {
        await apiPost<Entity>(
          `/lms/discussions/${thread.id}/posts/${post.id}/moderate/`,
          { hidden },
        );
        const rows = await apiFetch<Entity[]>(
          `/lms/discussions/${thread.id}/posts/`,
        );
        setDiscussionPosts(rows);
        return rows;
      },
      () => (hidden ? "Post hidden." : "Post restored."),
    );
  };

  const submitDiscussionReply = (event: React.FormEvent) => {
    event.preventDefault();
    if (!discussionDetail) return;
    const thread = discussionDetail;
    const body = replyForm.values.body;
    void action.run(
      async () => {
        await apiPost<Entity>(`/lms/discussions/${thread.id}/reply/`, { body });
        const rows = await apiFetch<Entity[]>(`/lms/discussions/${thread.id}/posts/`);
        setDiscussionPosts(rows);
        return rows;
      },
      () => {
        replyForm.reset();
        discussions.reload();
        return "Reply posted.";
      },
    );
  };

  const createAssignment = (event: React.FormEvent) => {
    event.preventDefault();
    const values = assignmentForm.values;
    void action.run(
      () =>
        apiPost<Entity>("/lms/assignments/", {
          classroom: values.classroom,
          title: values.title,
          description: values.description,
          instructions: values.instructions,
          due_at: values.dueAt ? new Date(values.dueAt).toISOString() : null,
          max_score: Number(values.maxScore) || 100,
        }),
      () => {
        assignmentForm.reset();
        assignments.reload();
        return "Assignment created.";
      },
    );
  };

  const submitReview = (event: React.FormEvent) => {
    event.preventDefault();
    if (!reviewing) return;
    const values = reviewForm.values;
    const body: Record<string, unknown> = {
      status: values.status,
      teacher_comment: values.teacherComment,
    };
    if (values.score) body.score = values.score;
    void action.run(
      () => apiPost<Entity>(`/lms/submissions/${reviewing.id}/review/`, body),
      () => {
        setReviewing(null);
        reviewForm.reset();
        submissions.reload();
        assignments.reload();
        return "Submission reviewed.";
      },
    );
  };

  const publish = (
    kind:
      | "classrooms"
      | "materials"
      | "announcements"
      | "discussions"
      | "quizzes"
      | "assignments",
    id: string,
    message: string,
  ) => {
    void action.run(
      () => apiPost<Entity>(`/lms/${kind}/${id}/publish/`),
      () => {
        if (kind === "classrooms") classrooms.reload();
        else if (kind === "materials") materials.reload();
        else if (kind === "announcements") announcements.reload();
        else if (kind === "discussions") discussions.reload();
        else if (kind === "quizzes") quizzes.reload();
        else assignments.reload();
        return message;
      },
    );
  };

  const lockDiscussion = (id: string) => {
    void action.run(
      () => apiPost<Entity>(`/lms/discussions/${id}/lock/`),
      () => {
        discussions.reload();
        return "Discussion locked.";
      },
    );
  };

  const download = async (material: Entity) => {
    setDownloading(material.id);
    try {
      const fileResult = await apiFetchBlob(
        `/lms/materials/${material.id}/download/`,
        text(material.filename, "learning-material"),
      );
      saveBlob(fileResult.blob, fileResult.filename);
    } catch (cause) {
      action.setError(cause instanceof Error ? cause.message : "Download failed.");
    } finally {
      setDownloading(null);
    }
  };

  const downloadSubmission = async (submission: Entity) => {
    setDownloadingSubmission(submission.id);
    try {
      const fileResult = await apiFetchBlob(
        `/lms/submissions/${submission.id}/download/`,
        text(submission.filename, "submission"),
      );
      saveBlob(fileResult.blob, fileResult.filename);
    } catch (cause) {
      action.setError(cause instanceof Error ? cause.message : "Download failed.");
    } finally {
      setDownloadingSubmission(null);
    }
  };

  return (
    <div className="page-stack">
      <PageHeading
        title="Learning materials & assignments"
        description="Create a classroom per subject offering, publish learning resources, announcements, discussions, and quizzes, set assignments, and review student work."
      />
      <ErrorBanner message={moderationAction.error} />
      <ErrorBanner
        message={
          action.error ||
          classrooms.error ||
          materials.error ||
          announcements.error ||
          discussions.error ||
          quizzes.error ||
          quizQuestions.error ||
          quizAttempts.error ||
          assignments.error ||
          submissions.error ||
          offerings.error ||
          subjects.error ||
          classLevels.error
        }
      />
      <Notice message={action.notice} />
      <Notice message={moderationAction.notice} />

      {canCreate ? (
        <div className="grid">
          <Panel title="New classroom" description="A classroom belongs to one subject offering.">
            <form className="form" onSubmit={createClassroom}>
              <SelectField
                label="Subject offering"
                value={classroomForm.values.offering}
                onChange={(value) => classroomForm.setField("offering", value)}
                options={offeringOptions}
                required
              />
              <TextField
                label="Classroom title"
                value={classroomForm.values.title}
                onChange={(value) => classroomForm.setField("title", value)}
                required
              />
              <TextAreaField
                label="Description"
                value={classroomForm.values.description}
                onChange={(value) => classroomForm.setField("description", value)}
              />
              <button type="submit" disabled={action.busy || !offeringOptions.length}>
                Create classroom
              </button>
            </form>
          </Panel>

          <Panel title="New learning material" description="A material has one active note, link, or file source.">
            <form className="form" onSubmit={createMaterial}>
              <SelectField
                label="Classroom"
                value={materialForm.values.classroom}
                onChange={(value) => materialForm.setField("classroom", value)}
                options={classroomOptions}
                required
              />
              <TextField
                label="Title"
                value={materialForm.values.title}
                onChange={(value) => materialForm.setField("title", value)}
                required
              />
              <SelectField
                label="Material type"
                value={materialForm.values.materialType}
                onChange={(value) => {
                  materialForm.setField("materialType", value);
                  setFile(null);
                }}
                options={MATERIAL_TYPES}
                required
              />
              <TextField
                label="Description"
                value={materialForm.values.description}
                onChange={(value) => materialForm.setField("description", value)}
              />
              {materialForm.values.materialType === "note" ? (
                <TextAreaField
                  label="Note content"
                  value={materialForm.values.content}
                  onChange={(value) => materialForm.setField("content", value)}
                  required
                />
              ) : null}
              {materialForm.values.materialType === "link" ? (
                <TextField
                  label="HTTPS URL"
                  type="url"
                  value={materialForm.values.externalUrl}
                  onChange={(value) => materialForm.setField("externalUrl", value)}
                  placeholder="https://example.com/resource"
                  required
                />
              ) : null}
              {materialForm.values.materialType === "file" ? (
                <label>
                  File
                  <input
                    type="file"
                    onChange={(event) => setFile(event.target.files?.[0] || null)}
                    required
                  />
                </label>
              ) : null}
              <button type="submit" disabled={action.busy || !classroomOptions.length}>
                Create material
              </button>
            </form>
          </Panel>
        </div>
      ) : (
        <Panel title="Read-only access" description="Your role can view classroom materials but cannot change them." />
      )}

      {canCreate ? (
        <Panel title="New assignment" description="Assignments are visible to students only after the classroom and assignment are published.">
          <form className="form" onSubmit={createAssignment}>
            <SelectField
              label="Classroom"
              value={assignmentForm.values.classroom}
              onChange={(value) => assignmentForm.setField("classroom", value)}
              options={classroomOptions}
              required
            />
            <TextField
              label="Title"
              value={assignmentForm.values.title}
              onChange={(value) => assignmentForm.setField("title", value)}
              required
            />
            <TextField
              label="Description"
              value={assignmentForm.values.description}
              onChange={(value) => assignmentForm.setField("description", value)}
            />
            <TextAreaField
              label="Instructions"
              value={assignmentForm.values.instructions}
              onChange={(value) => assignmentForm.setField("instructions", value)}
            />
            <TextField
              label="Due date and time"
              type="datetime-local"
              value={assignmentForm.values.dueAt}
              onChange={(value) => assignmentForm.setField("dueAt", value)}
            />
            <TextField
              label="Maximum score"
              type="number"
              value={assignmentForm.values.maxScore}
              onChange={(value) => assignmentForm.setField("maxScore", value)}
              required
            />
            <button type="submit" disabled={action.busy || !classroomOptions.length}>
              Create assignment
            </button>
          </form>
        </Panel>
      ) : null}

      {canCreate ? (
        <Panel title="New announcement" description="Announcements are visible to students only after the classroom and announcement are published.">
          <form className="form" onSubmit={createAnnouncement}>
            <SelectField
              label="Classroom"
              value={announcementForm.values.classroom}
              onChange={(value) => announcementForm.setField("classroom", value)}
              options={classroomOptions}
              required
            />
            <TextField
              label="Title"
              value={announcementForm.values.title}
              onChange={(value) => announcementForm.setField("title", value)}
              required
            />
            <TextAreaField
              label="Notice"
              value={announcementForm.values.body}
              onChange={(value) => announcementForm.setField("body", value)}
              required
            />
            <button type="submit" disabled={action.busy || !classroomOptions.length}>
              Create announcement
            </button>
          </form>
        </Panel>
      ) : null}

      {canCreate ? (
        <Panel title="New discussion thread" description="Published threads are visible to students in matching classes. Locked threads stop new replies.">
          <form className="form" onSubmit={createDiscussion}>
            <SelectField
              label="Classroom"
              value={discussionForm.values.classroom}
              onChange={(value) => discussionForm.setField("classroom", value)}
              options={classroomOptions}
              required
            />
            <TextField
              label="Title"
              value={discussionForm.values.title}
              onChange={(value) => discussionForm.setField("title", value)}
              required
            />
            <TextAreaField
              label="Prompt"
              value={discussionForm.values.body}
              onChange={(value) => discussionForm.setField("body", value)}
            />
            <button type="submit" disabled={action.busy || !classroomOptions.length}>
              Create discussion
            </button>
          </form>
        </Panel>
      ) : null}

      {canCreate ? (
        <Panel title="New quiz" description="Quizzes are visible to students only after the classroom and quiz are published.">
          <form className="form" onSubmit={createQuiz}>
            <SelectField
              label="Classroom"
              value={quizForm.values.classroom}
              onChange={(value) => quizForm.setField("classroom", value)}
              options={classroomOptions}
              required
            />
            <TextField
              label="Title"
              value={quizForm.values.title}
              onChange={(value) => quizForm.setField("title", value)}
              required
            />
            <TextAreaField
              label="Instructions"
              value={quizForm.values.instructions}
              onChange={(value) => quizForm.setField("instructions", value)}
            />
            <TextField
              label="Opens at (optional)"
              type="datetime-local"
              value={quizForm.values.availableFrom}
              onChange={(value) => quizForm.setField("availableFrom", value)}
            />
            <TextField
              label="Closes at (optional)"
              type="datetime-local"
              value={quizForm.values.availableUntil}
              onChange={(value) => quizForm.setField("availableUntil", value)}
            />
            <button type="submit" disabled={action.busy || !classroomOptions.length}>
              Create quiz
            </button>
          </form>
        </Panel>
      ) : null}

      {canCreate ? (
        <Panel title="New quiz question" description="Add one single-choice question at a time. Enter choices one per line and mark the correct choice number.">
          <form className="form" onSubmit={createQuizQuestion}>
            <SelectField
              label="Quiz"
              value={questionForm.values.quiz}
              onChange={(value) => questionForm.setField("quiz", value)}
              options={quizOptions}
              required
            />
            <TextAreaField
              label="Question prompt"
              value={questionForm.values.prompt}
              onChange={(value) => questionForm.setField("prompt", value)}
              required
            />
            <TextField
              label="Points"
              type="number"
              value={questionForm.values.points}
              onChange={(value) => questionForm.setField("points", value)}
              required
            />
            <TextAreaField
              label="Choices (one per line)"
              value={questionForm.values.choices}
              onChange={(value) => questionForm.setField("choices", value)}
              required
            />
            <TextField
              label="Correct choice number"
              type="number"
              value={questionForm.values.correctChoice}
              onChange={(value) => questionForm.setField("correctChoice", value)}
              required
            />
            <button type="submit" disabled={action.busy || !quizOptions.length}>
              Create question
            </button>
          </form>
        </Panel>
      ) : null}

      <Panel title="Classrooms">
        {classrooms.loading ? <LoadingState /> : null}
        <DataTable
          rows={classrooms.data}
          empty="No classrooms are available for your scope."
          columns={[
            { key: "title", label: "Classroom", render: (row) => text(row.title) },
            {
              key: "offering",
              label: "Subject offering",
              render: (row) => text(row.offering_label, offeringOptions.find((option) => option.value === row.offering)?.label || text(row.offering)),
            },
            { key: "status", label: "Status", render: (row) => <StatusBadge value={row.status} /> },
            {
              key: "actions",
              label: "Actions",
              render: (row) =>
                canPublish && row.status !== "published" ? (
                  <button
                    type="button"
                    className="small-button"
                    disabled={action.busy}
                    onClick={() => publish("classrooms", row.id, "Classroom published.")}
                  >
                    Publish
                  </button>
                ) : (
                  <span className="muted">{row.status === "published" ? "Published" : "Draft"}</span>
                ),
            },
          ]}
        />
      </Panel>

      <Panel title="Announcements" description="Publish classroom notices for students in matching classes.">
        {announcements.loading ? <LoadingState /> : null}
        <DataTable
          rows={announcements.data}
          empty="No announcements are available for your scope."
          columns={[
            {
              key: "title",
              label: "Announcement",
              render: (row) => (
                <div>
                  {text(row.title)}
                  <div className="muted small">{text(row.body)}</div>
                </div>
              ),
            },
            { key: "classroom", label: "Classroom", render: (row) => text(row.classroom_title, text(row.classroom)) },
            { key: "subject", label: "Subject", render: (row) => text((row.subject as Entity | undefined)?.name, "-") },
            { key: "status", label: "Status", render: (row) => <StatusBadge value={row.status} /> },
            { key: "published", label: "Published", render: (row) => shortDate(row.published_at) },
            {
              key: "actions",
              label: "Actions",
              render: (row) =>
                canPublish && row.status !== "published" ? (
                  <button
                    type="button"
                    className="small-button"
                    disabled={action.busy}
                    onClick={() => publish("announcements", row.id, "Announcement published.")}
                  >
                    Publish
                  </button>
                ) : (
                  <span className="muted">{row.status === "published" ? "Published" : "Draft"}</span>
                ),
            },
          ]}
        />
      </Panel>

      <Panel title="Discussions" description="Publish class discussion threads, review posts, and lock them when replies should stop.">
        {discussions.loading ? <LoadingState /> : null}
        {discussionError ? <ErrorBanner message={discussionError} /> : null}
        <DataTable
          rows={discussions.data}
          empty="No discussions are available for your scope."
          columns={[
            {
              key: "title",
              label: "Discussion",
              render: (row) => (
                <div>
                  {text(row.title)}
                  <div className="muted small">{text(row.body)}</div>
                </div>
              ),
            },
            { key: "classroom", label: "Classroom", render: (row) => text(row.classroom_title, text(row.classroom)) },
            { key: "subject", label: "Subject", render: (row) => text((row.subject as Entity | undefined)?.name, "-") },
            { key: "posts", label: "Posts", render: (row) => text(row.post_count, "0") },
            { key: "status", label: "Status", render: (row) => <StatusBadge value={row.status} /> },
            {
              key: "actions",
              label: "Actions",
              render: (row) => (
                <div className="row-actions">
                  <button
                    type="button"
                    className="small-button secondary"
                    disabled={loadingDiscussion === String(row.id)}
                    aria-expanded={discussionDetail?.id === row.id}
                    onClick={() => void toggleDiscussionPosts(row)}
                  >
                    {loadingDiscussion === String(row.id)
                      ? "Loading..."
                      : discussionDetail?.id === row.id
                        ? "Hide posts"
                        : "View posts"}
                  </button>
                  {canPublish && row.status === "draft" ? (
                    <button type="button" className="small-button" disabled={action.busy} onClick={() => publish("discussions", row.id, "Discussion published.")}>
                      Publish
                    </button>
                  ) : null}
                  {canPublish && row.status !== "locked" && row.status !== "draft" ? (
                    <button type="button" className="small-button secondary" disabled={action.busy} onClick={() => lockDiscussion(row.id)}>
                      Lock
                    </button>
                  ) : null}
                  {row.status === "draft" ? <span className="muted">Draft</span> : null}
                  {row.status === "locked" ? <span className="muted">Locked</span> : null}
                </div>
              ),
            },
          ]}
        />
        {discussionDetail ? (
          <div className="table-wrap">
            <div className="muted small">Discussion posts: {text(discussionDetail.title)}</div>
            {!discussionPosts?.length ? (
              <p className="muted">No posts recorded.</p>
            ) : (
              <dl className="result-list">
                {discussionPosts.map((post) => {
                  const student = post.student as Entity | undefined;
                  return (
                    <Fragment key={String(post.id)}>
                      <dt>
                        {text(post.author_name, "User")}
                        {student ? <span className="muted small"> {text(student.admission_number)}</span> : null}
                      </dt>
                      <dd>
                        {text(post.body)}
                        {post.is_hidden ? <div><StatusBadge value="hidden" /></div> : null}
                        {post.created_at ? <div className="muted small">{shortDate(post.created_at)}</div> : null}
                        {canReview ? (
                          <button
                            type="button"
                            className="small-button secondary"
                            disabled={moderationAction.busy}
                            aria-label={`${post.is_hidden ? "Unhide" : "Hide"} post by ${text(post.author_name, "User")}`}
                            onClick={() => moderatePost(discussionDetail, post)}
                          >
                            {post.is_hidden ? "Unhide post" : "Hide post"}
                          </button>
                        ) : null}
                      </dd>
                    </Fragment>
                  );
                })}
              </dl>
            )}
            {canReply && discussionDetail.status === "published" ? (
              <form className="form" onSubmit={submitDiscussionReply}>
                <TextAreaField
                  label="Reply"
                  value={replyForm.values.body}
                  onChange={(value) => replyForm.setField("body", value)}
                  required
                />
                <button type="submit" disabled={action.busy}>
                  {action.busy ? "Posting..." : "Post reply"}
                </button>
              </form>
            ) : null}
          </div>
        ) : null}
      </Panel>

      <Panel title="Quizzes" description="Publish single-choice quizzes for students and close them when attempts should stop.">
        {quizzes.loading ? <LoadingState /> : null}
        <DataTable
          rows={quizzes.data}
          empty="No quizzes are available for your scope."
          columns={[
            {
              key: "title",
              label: "Quiz",
              render: (row) => (
                <div>
                  {text(row.title)}
                  <div className="muted small">{text(row.instructions)}</div>
                </div>
              ),
            },
            { key: "classroom", label: "Classroom", render: (row) => text(row.classroom_title, text(row.classroom)) },
            { key: "subject", label: "Subject", render: (row) => text((row.subject as Entity | undefined)?.name, "-") },
            { key: "questions", label: "Questions", render: (row) => text(row.question_count, "0") },
            { key: "attempts", label: "Attempts", render: (row) => text(row.attempt_count, "0") },
            { key: "max", label: "Max score", render: (row) => text(row.max_score, "0") },
            {
              key: "availability",
              label: "Availability",
              render: (row) => availabilityLabel(row.available_from, row.available_until),
            },
            { key: "status", label: "Status", render: (row) => <StatusBadge value={row.status} /> },
            {
              key: "actions",
              label: "Actions",
              render: (row) => (
                <div className="row-actions">
                  {canPublish && row.status === "draft" ? (
                    <button type="button" className="small-button" disabled={action.busy} onClick={() => publish("quizzes", row.id, "Quiz published.")}>
                      Publish
                    </button>
                  ) : null}
                  {canPublish && row.status === "published" ? (
                    <button type="button" className="small-button secondary" disabled={action.busy} onClick={() => closeQuiz(row.id)}>
                      Close
                    </button>
                  ) : null}
                  {row.status === "closed" ? <span className="muted">Closed</span> : null}
                </div>
              ),
            },
          ]}
        />
      </Panel>

      <Panel title="Quiz questions" description="Questions and answer choices for quizzes in your scope.">
        {quizQuestions.loading ? <LoadingState /> : null}
        <DataTable
          rows={quizQuestions.data}
          empty="No quiz questions are available for your scope."
          columns={[
            { key: "prompt", label: "Question", render: (row) => text(row.prompt) },
            { key: "quiz", label: "Quiz", render: (row) => text(row.quiz_title, text(row.quiz)) },
            { key: "points", label: "Points", render: (row) => text(row.points, "0") },
            { key: "choices", label: "Choices", render: (row) => text((row.choices as Entity[] | undefined)?.length, "0") },
          ]}
        />
      </Panel>

      <Panel title="Quiz attempts" description="Submitted quiz attempts and auto-graded scores.">
        {quizAttempts.loading ? <LoadingState /> : null}
        <DataTable
          rows={quizAttempts.data}
          empty="No quiz attempts are available for your scope."
          columns={[
            { key: "student", label: "Student", render: (row) => text((row.student as Entity | undefined)?.full_name, "-") },
            { key: "quiz", label: "Quiz", render: (row) => text(row.quiz_title, text(row.quiz)) },
            { key: "score", label: "Score", render: (row) => `${text(row.score, "0")} / ${text(row.max_score, "0")}` },
            { key: "submitted", label: "Submitted", render: (row) => shortDate(row.submitted_at) },
            {
              key: "actions",
              label: "Actions",
              render: (row) =>
                canReview ? (
                  <button
                    type="button"
                    className="small-button"
                    disabled={action.busy}
                    aria-label={`Review score for ${text((row.student as Entity | undefined)?.full_name, "student")}`}
                    onClick={() => {
                      setReviewingAttempt(row);
                      quizReviewForm.setValues({ score: String(row.score) });
                    }}
                  >
                    Review score
                  </button>
                ) : (
                  <span className="muted">No actions</span>
                ),
            },
          ]}
        />
      </Panel>

      {reviewingAttempt ? (
        <Panel
          title={`Review quiz score - ${text((reviewingAttempt.student as Entity | undefined)?.full_name, "student")}`}
          description="Override the auto-graded score for this scoped quiz attempt."
        >
          <form className="form" onSubmit={submitQuizReview}>
            <TextField
              label="Revised score"
              type="number"
              value={quizReviewForm.values.score}
              onChange={(value) => quizReviewForm.setField("score", value)}
              min="0"
              max={String(reviewingAttempt.max_score)}
              required
            />
            <div className="row-actions">
              <button type="submit" disabled={action.busy}>Save quiz score</button>
              <button
                type="button"
                className="secondary"
                disabled={action.busy}
                onClick={() => {
                  setReviewingAttempt(null);
                  quizReviewForm.reset();
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        </Panel>
      ) : null}

      <Panel title="Assignments" description="Publish assignments for students and track submissions.">
        {assignments.loading ? <LoadingState /> : null}
        <DataTable
          rows={assignments.data}
          empty="No assignments are available for your scope."
          columns={[
            { key: "title", label: "Assignment", render: (row) => text(row.title) },
            { key: "classroom", label: "Classroom", render: (row) => text(row.classroom_title, text(row.classroom)) },
            { key: "subject", label: "Subject", render: (row) => text((row.subject as Entity | undefined)?.name, "-") },
            { key: "due", label: "Due", render: (row) => shortDate(row.due_at) },
            { key: "status", label: "Status", render: (row) => <StatusBadge value={row.status} /> },
            {
              key: "submissions",
              label: "Submissions",
              render: (row) => `${text(row.submission_count, "0")} total / ${text(row.graded_count, "0")} graded`,
            },
            {
              key: "actions",
              label: "Actions",
              render: (row) =>
                canPublish && row.status !== "published" ? (
                  <button
                    type="button"
                    className="small-button"
                    disabled={action.busy}
                    onClick={() => publish("assignments", row.id, "Assignment published.")}
                  >
                    Publish
                  </button>
                ) : (
                  <span className="muted">{row.status === "published" ? "Published" : "Draft"}</span>
                ),
            },
          ]}
        />
      </Panel>

      <Panel title="Submissions" description="Review student submissions for assignments in your scope.">
        {submissions.loading ? <LoadingState /> : null}
        <DataTable
          rows={submissions.data}
          empty="No student submissions are available for your scope."
          columns={[
            { key: "student", label: "Student", render: (row) => text((row.student as Entity | undefined)?.full_name, "-") },
            { key: "assignment", label: "Assignment", render: (row) => text(row.assignment_title, text(row.assignment)) },
            { key: "submitted", label: "Submitted", render: (row) => shortDate(row.submitted_at) },
            { key: "late", label: "Late", render: (row) => (row.is_late ? "Yes" : "No") },
            { key: "status", label: "Status", render: (row) => <StatusBadge value={row.status} /> },
            { key: "score", label: "Score", render: (row) => text(row.score) },
            {
              key: "actions",
              label: "Actions",
              render: (row) => (
                <div className="row-actions">
                  {row.has_file && canDownload ? (
                    <button
                      type="button"
                      className="small-button secondary"
                      disabled={downloadingSubmission === row.id}
                      onClick={() => void downloadSubmission(row)}
                    >
                      {downloadingSubmission === row.id ? "Downloading..." : "Download"}
                    </button>
                  ) : null}
                  {canReview ? (
                    <button
                      type="button"
                      className="small-button"
                      disabled={action.busy}
                      onClick={() => {
                        setReviewing(row);
                        reviewForm.setValues({
                          status: text(row.status, "graded"),
                          score: row.score ? text(row.score) : "",
                          teacherComment: text(row.teacher_comment, ""),
                        });
                      }}
                    >
                      Review
                    </button>
                  ) : null}
                </div>
              ),
            },
          ]}
        />
      </Panel>

      {reviewing ? (
        <Panel
          title={`Review submission - ${text((reviewing.student as Entity | undefined)?.full_name, "Student")}`}
          description="Record a score and feedback, or return the work for revision."
        >
          <form className="form" onSubmit={submitReview}>
            <SelectField
              label="Status"
              value={reviewForm.values.status}
              onChange={(value) => reviewForm.setField("status", value)}
              options={[
                { value: "graded", label: "Graded" },
                { value: "returned", label: "Returned for revision" },
              ]}
              required
            />
            <TextField
              label="Score"
              type="number"
              value={reviewForm.values.score}
              onChange={(value) => reviewForm.setField("score", value)}
            />
            <TextAreaField
              label="Teacher comment"
              value={reviewForm.values.teacherComment}
              onChange={(value) => reviewForm.setField("teacherComment", value)}
            />
            <div className="row-actions">
              <button type="submit" disabled={action.busy}>
                Save review
              </button>
              <button
                type="button"
                className="secondary"
                disabled={action.busy}
                onClick={() => {
                  setReviewing(null);
                  reviewForm.reset();
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        </Panel>
      ) : null}

      <Panel title="Learning materials" description="Only published materials are visible to students in matching classes.">
        {materials.loading ? <LoadingState /> : null}
        <DataTable
          rows={materials.data}
          empty="No learning materials are available for your scope."
          columns={[
            { key: "title", label: "Material", render: (row) => text(row.title) },
            { key: "classroom", label: "Classroom", render: (row) => text(row.classroom_title, text(row.classroom)) },
            { key: "subject", label: "Subject", render: (row) => text((row.subject as Entity | undefined)?.name, "-") },
            { key: "type", label: "Type", render: (row) => text(row.material_type) },
            { key: "status", label: "Status", render: (row) => <StatusBadge value={row.status} /> },
            {
              key: "actions",
              label: "Actions",
              render: (row) => (
                <div className="row-actions">
                  {canPublish && row.status !== "published" ? (
                    <button
                      type="button"
                      className="small-button"
                      disabled={action.busy}
                      onClick={() => publish("materials", row.id, "Material published.")}
                    >
                      Publish
                    </button>
                  ) : null}
                  {row.material_type === "link" && row.external_url ? (
                    <a href={String(row.external_url)} target="_blank" rel="noreferrer">
                      Open link
                    </a>
                  ) : null}
                  {row.material_type === "file" && row.has_file && canDownload ? (
                    <button
                      type="button"
                      className="small-button secondary"
                      disabled={downloading === row.id}
                      onClick={() => void download(row)}
                    >
                      {downloading === row.id ? "Downloading..." : "Download"}
                    </button>
                  ) : null}
                  {row.material_type === "note" ? <span className="muted">{text(row.content)}</span> : null}
                </div>
              ),
            },
          ]}
        />
      </Panel>
    </div>
  );
}
