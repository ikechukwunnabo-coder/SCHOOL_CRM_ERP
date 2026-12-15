import { Fragment, useEffect, useState, type FormEvent } from "react";
import { apiFetch, apiFetchBlob, saveBlob } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/permissions";
import { EmptyState, ErrorBanner, LoadingState, Notice, PageHeading, StatusBadge } from "../components/Feedback";
import { SelectField, TextAreaField, TextField } from "../components/FormControls";
import { Panel } from "../components/Panel";
import { useAction } from "../hooks/useAction";
import { useForm } from "../hooks/useForm";

type IdNameCode = { id: string; name: string; code: string };

type TeacherProfile = {
  employee_id: string | null;
  employee_number: string | null;
  full_name: string;
  email: string;
  institution_id: string;
  campus: IdNameCode | null;
  assignment_count: number;
  workload_hours: number;
};

type Assignment = {
  id: string;
  role: string;
  status: string;
  start_date: string;
  end_date: string;
  workload_hours: number;
  session: IdNameCode;
  term: IdNameCode | null;
  class_level: IdNameCode;
  arm: IdNameCode | null;
  subject: IdNameCode;
  offering_id: string;
  student_count: number;
  published_material_count: number;
};

type StudentRow = {
  id: string;
  admission_number: string;
  full_name: string;
  status: string;
  session: IdNameCode;
  class_level: IdNameCode;
  arm: IdNameCode | null;
  offering_ids: string[];
};

type TimetableSlot = {
  id: string;
  day_of_week: number;
  period: number;
  room: string;
  recurrence: string;
  teacher: string;
  subject: IdNameCode;
  session: IdNameCode;
  class_level: IdNameCode;
  arm: IdNameCode | null;
  timetable: { id: string; name: string; version: number };
};

type AttendanceSummary = Record<string, number> & { total: number };

type AttendanceSessionRow = {
  id: string;
  date: string;
  status: string;
  subject: IdNameCode;
  session: IdNameCode;
  term: IdNameCode | null;
  class_level: IdNameCode;
  arm: IdNameCode | null;
  attendance: AttendanceSummary;
};

type TeacherAttendanceRow = {
  id: string;
  date: string;
  status: string;
  approval_status: string;
};

type LearningMaterial = {
  id: string;
  title: string;
  description: string;
  material_type: string;
  classroom: { id: string; title: string };
  subject: IdNameCode;
  content: string;
  external_url: string;
  published_at: string | null;
  has_download: boolean;
};

type Announcement = {
  id: string;
  title: string;
  body: string;
  classroom: { id: string; title: string };
  subject: IdNameCode;
  published_at: string | null;
};

type LmsAssignment = {
  id: string;
  title: string;
  description: string;
  status: string;
  due_at: string | null;
  max_score: number;
  is_open: boolean;
  classroom: { id: string; title: string };
  subject: IdNameCode;
  submission_count: number;
  published_at: string | null;
};

type Submission = {
  id: string;
  assignment: {
    id: string;
    title: string;
    max_score: number;
    due_at: string | null;
    classroom: { id: string; title: string };
    subject: IdNameCode;
  };
  student: { id: string; admission_number: string; full_name: string };
  status: string;
  text_response: string;
  has_file: boolean;
  filename: string;
  is_late: boolean;
  submitted_at: string | null;
  score: string | null;
  teacher_comment: string;
  graded_at: string | null;
};

type Discussion = {
  id: string;
  title: string;
  body: string;
  status: string;
  classroom: { id: string; title: string };
  subject: IdNameCode;
  post_count: number;
  published_at: string | null;
};

type DiscussionPost = {
  id: string;
  author_name: string;
  student: { id: string; admission_number: string; full_name: string } | null;
  body: string;
  is_hidden: boolean;
  created_at: string | null;
};

type Quiz = {
  id: string;
  title: string;
  instructions: string;
  status: string;
  available_from: string | null;
  available_until: string | null;
  is_open: boolean;
  classroom: { id: string; title: string };
  subject: IdNameCode;
  question_count: number;
  attempt_count: number;
  published_at: string | null;
  closed_at: string | null;
};

type QuizAttempt = {
  id: string;
  quiz: {
    id: string;
    title: string;
    status: string;
    is_open: boolean;
    classroom: { id: string; title: string };
    subject: IdNameCode;
  };
  student: { id: string; admission_number: string; full_name: string };
  score: number;
  max_score: number;
  submitted_at: string | null;
};

type QuizAttemptAnswer = {
  id: string;
  question: string;
  question_prompt: string;
  selected_choice: string;
  selected_choice_text: string;
  is_correct: boolean;
  points_awarded: number;
};

type QuizAttemptDetail = {
  id: string;
  quiz: string;
  quiz_title: string;
  student: { id: string; admission_number: string; full_name: string };
  score: number;
  max_score: number;
  submitted_at: string | null;
  answers: QuizAttemptAnswer[];
};

type TeacherPortalPayload = {
  teacher: TeacherProfile;
  assignments: Assignment[];
  students: StudentRow[];
  timetable_slots: TimetableSlot[];
  attendance: {
    summary: AttendanceSummary;
    recent_sessions: AttendanceSessionRow[];
    teacher_summary: { statuses: AttendanceSummary; approval: AttendanceSummary };
    teacher_recent: TeacherAttendanceRow[];
  };
  materials: LearningMaterial[];
  announcements: Announcement[];
  lms_assignments: LmsAssignment[];
  submissions: Submission[];
  discussions: Discussion[];
  quizzes: Quiz[];
  quiz_attempts: QuizAttempt[];
};

const DAY_NAMES = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function classLabel(value: { name: string } | null, arm: { name: string } | null): string {
  return [value?.name, arm?.name].filter(Boolean).join(" - ") || "-";
}

function dayName(day: number): string {
  return DAY_NAMES[day] || String(day);
}

function availabilityLabel(from: string | null, until: string | null): string {
  if (!from && !until) return "Always open once published";
  return `${from?.slice(0, 10) || "Start"} - ${until?.slice(0, 10) || "No end"}`;
}

function SummaryList({ summary }: { summary: AttendanceSummary }) {
  return (
    <dl className="result-list">
      {Object.entries(summary)
        .filter(([key]) => key !== "total")
        .map(([key, value]) => (
          <Fragment key={key}>
            <dt>{key.replace(/_/g, " ")}</dt>
            <dd>{value}</dd>
          </Fragment>
        ))}
      <dt>total</dt>
      <dd>{summary.total}</dd>
    </dl>
  );
}

export function TeacherPortalPage() {
  const { user } = useAuth();
  const reviewAction = useAction();
  const reviewForm = useForm({ status: "graded", score: "", teacherComment: "" });
  const quizReviewAction = useAction();
  const quizReviewForm = useForm({ score: "" });
  const discussionAction = useAction();
  const moderationAction = useAction();
  const replyForm = useForm({ body: "" });
  const [portal, setPortal] = useState<TeacherPortalPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [downloadingMaterial, setDownloadingMaterial] = useState<string | null>(null);
  const [materialError, setMaterialError] = useState<string | null>(null);
  const [downloadingSubmission, setDownloadingSubmission] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState<Submission | null>(null);
  const [quizAttemptDetail, setQuizAttemptDetail] = useState<QuizAttemptDetail | null>(null);
  const [loadingAttempt, setLoadingAttempt] = useState<string | null>(null);
  const [quizAttemptError, setQuizAttemptError] = useState<string | null>(null);
  const [reviewingAttempt, setReviewingAttempt] = useState<QuizAttempt | null>(null);
  const [discussionPosts, setDiscussionPosts] = useState<DiscussionPost[] | null>(null);
  const [discussionDetailId, setDiscussionDetailId] = useState<string | null>(null);
  const [loadingDiscussion, setLoadingDiscussion] = useState<string | null>(null);
  const [discussionError, setDiscussionError] = useState<string | null>(null);
  const canReview = can(user, "lms", "update");
  const canReply = can(user, "lms", "update");
  const canDownload = can(user, "lms", "download");

  useEffect(() => {
    apiFetch<TeacherPortalPayload>("/portal/")
      .then(setPortal)
      .catch((cause: Error) => setError(cause.message));
  }, []);

  const downloadMaterial = async (material: LearningMaterial) => {
    setDownloadingMaterial(material.id);
    setMaterialError(null);
    try {
      const fileResult = await apiFetchBlob(
        `/lms/materials/${material.id}/download/`,
        material.title || "material",
      );
      saveBlob(fileResult.blob, fileResult.filename);
    } catch (cause) {
      setMaterialError(cause instanceof Error ? cause.message : "Download failed.");
    } finally {
      setDownloadingMaterial(null);
    }
  };

  const downloadSubmission = async (submission: Submission) => {
    setDownloadingSubmission(submission.id);
    setDownloadError(null);
    try {
      const fileResult = await apiFetchBlob(
        `/lms/submissions/${submission.id}/download/`,
        submission.filename || "submission",
      );
      saveBlob(fileResult.blob, fileResult.filename);
    } catch (cause) {
      setDownloadError(cause instanceof Error ? cause.message : "Download failed.");
    } finally {
      setDownloadingSubmission(null);
    }
  };

  const openReview = (submission: Submission) => {
    setReviewing(submission);
    reviewForm.setValues({
      status: submission.status === "returned" ? "returned" : "graded",
      score: submission.score ?? "",
      teacherComment: submission.teacher_comment || "",
    });
    reviewAction.setError(null);
    reviewAction.setNotice(null);
  };

  const submitReview = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!reviewing) return;
    const saved = await reviewAction.run(
      async () => {
        const reviewed = await apiFetch<Submission>(
          `/lms/submissions/${reviewing.id}/review/`,
          {
            method: "POST",
            body: JSON.stringify({
              status: reviewForm.values.status,
              score: reviewForm.values.score.trim() || null,
              teacher_comment: reviewForm.values.teacherComment,
            }),
          },
        );
        setPortal(await apiFetch<TeacherPortalPayload>("/portal/"));
        return reviewed;
      },
      () => "Submission review saved.",
    );
    if (saved) {
      setReviewing(null);
      reviewForm.reset();
    }
  };

  const toggleDiscussionPosts = async (discussion: Discussion) => {
    if (discussionDetailId === discussion.id) {
      setDiscussionDetailId(null);
      setDiscussionPosts(null);
      return;
    }
    setDiscussionDetailId(null);
    setDiscussionPosts(null);
    setDiscussionError(null);
    setLoadingDiscussion(discussion.id);
    try {
      const rows = await apiFetch<DiscussionPost[]>(`/lms/discussions/${discussion.id}/posts/`);
      setDiscussionPosts(rows);
      setDiscussionDetailId(discussion.id);
    } catch (cause) {
      setDiscussionError(cause instanceof Error ? cause.message : "Could not load discussion posts.");
    } finally {
      setLoadingDiscussion(null);
    }
  };

  const openQuizReview = (attempt: QuizAttempt) => {
    setReviewingAttempt(attempt);
    quizReviewForm.setValues({ score: String(attempt.score) });
    quizReviewAction.setError(null);
    quizReviewAction.setNotice(null);
  };

  const submitQuizReview = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!reviewingAttempt) return;
    const saved = await quizReviewAction.run(
      async () => {
        const reviewed = await apiFetch<QuizAttempt>(
          `/lms/quiz-attempts/${reviewingAttempt.id}/review/`,
          {
            method: "POST",
            body: JSON.stringify({ score: Number(quizReviewForm.values.score) }),
          },
        );
        setPortal(await apiFetch<TeacherPortalPayload>("/portal/"));
        return reviewed;
      },
      () => "Quiz score saved.",
    );
    if (saved) {
      setReviewingAttempt(null);
      quizReviewForm.reset();
    }
  };

  const moderatePost = async (threadId: string, post: DiscussionPost) => {
    const hidden = !post.is_hidden;
    await moderationAction.run(
      async () => {
        await apiFetch<DiscussionPost>(
          `/lms/discussions/${threadId}/posts/${post.id}/moderate/`,
          {
            method: "POST",
            body: JSON.stringify({ hidden }),
          },
        );
        setDiscussionPosts(
          await apiFetch<DiscussionPost[]>(`/lms/discussions/${threadId}/posts/`),
        );
        return hidden;
      },
      () => (hidden ? "Post hidden." : "Post restored."),
    );
  };

  const submitDiscussionReply = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!discussionDetailId) return;
    const posted = await discussionAction.run(
      async () => {
        const post = await apiFetch<DiscussionPost>(
          `/lms/discussions/${discussionDetailId}/reply/`,
          {
            method: "POST",
            body: JSON.stringify({ body: replyForm.values.body }),
          },
        );
        setDiscussionPosts(
          await apiFetch<DiscussionPost[]>(`/lms/discussions/${discussionDetailId}/posts/`),
        );
        setPortal(await apiFetch<TeacherPortalPayload>("/portal/"));
        return post;
      },
      () => "Reply posted.",
    );
    if (posted) replyForm.reset();
  };

  const toggleQuizAttempt = async (attempt: QuizAttempt) => {
    if (quizAttemptDetail?.id === attempt.id) {
      setQuizAttemptDetail(null);
      return;
    }
    setQuizAttemptDetail(null);
    setQuizAttemptError(null);
    setLoadingAttempt(attempt.id);
    try {
      setQuizAttemptDetail(await apiFetch<QuizAttemptDetail>(`/lms/quiz-attempts/${attempt.id}/`));
    } catch (cause) {
      setQuizAttemptError(cause instanceof Error ? cause.message : "Could not load quiz answers.");
    } finally {
      setLoadingAttempt(null);
    }
  };

  if (error) return <ErrorBanner message={error} />;
  if (!portal) return <LoadingState label="Loading teacher portal..." />;

  return (
    <div className="page-stack">
      <PageHeading
        title="Teacher portal"
        description="Your assignments, classes, students, timetable, attendance, published LMS activity, downloadable materials, recent submissions with scoped review, discussion posts, and quiz attempts."
      />

      <ErrorBanner message={reviewAction.error} />
      <ErrorBanner message={quizReviewAction.error} />
      <ErrorBanner message={moderationAction.error} />
      <Notice message={reviewAction.notice} />
      <Notice message={quizReviewAction.notice} />
      <Notice message={moderationAction.notice} />

      <Panel
        title={portal.teacher.full_name || "Teacher profile"}
        description="Signed-in teacher overview"
      >
        <dl className="result-list">
          <dt>Employee number</dt>
          <dd>{portal.teacher.employee_number || "-"}</dd>
          <dt>Email</dt>
          <dd>{portal.teacher.email || "-"}</dd>
          <dt>Campus</dt>
          <dd>{portal.teacher.campus?.name || "-"}</dd>
          <dt>Active assignments</dt>
          <dd>{portal.teacher.assignment_count}</dd>
          <dt>Workload hours</dt>
          <dd>{portal.teacher.workload_hours}</dd>
        </dl>
      </Panel>

      <div className="grid">
        <Panel title="Attendance summary" description="Assigned classes over the last 14 days.">
          <SummaryList summary={portal.attendance.summary} />
        </Panel>
        <Panel title="My attendance" description="Recent teacher attendance and approval status.">
          {!portal.attendance.teacher_recent.length ? (
            <EmptyState>No teacher attendance records.</EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Status</th>
                    <th>Approval</th>
                  </tr>
                </thead>
                <tbody>
                  {portal.attendance.teacher_recent.map((record) => (
                    <tr key={record.id}>
                      <td>{record.date}</td>
                      <td><StatusBadge value={record.status} /></td>
                      <td><StatusBadge value={record.approval_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <dl className="result-list">
            <dt>Approved</dt>
            <dd>{portal.attendance.teacher_summary.approval.approved ?? 0}</dd>
            <dt>Draft</dt>
            <dd>{portal.attendance.teacher_summary.approval.draft ?? 0}</dd>
          </dl>
        </Panel>
      </div>

      <Panel title="Assignments" description="Active subject offerings assigned to you.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Subject</th>
                <th>Class</th>
                <th>Session</th>
                <th>Role</th>
                <th>Workload</th>
                <th>Students</th>
                <th>Materials</th>
                <th>Dates</th>
              </tr>
            </thead>
            <tbody>
              {portal.assignments.map((assignment) => (
                <tr key={assignment.id}>
                  <td>{assignment.subject.name}</td>
                  <td>{classLabel(assignment.class_level, assignment.arm)}</td>
                  <td>{assignment.session.name}</td>
                  <td>{assignment.role}</td>
                  <td>{assignment.workload_hours}</td>
                  <td>{assignment.student_count}</td>
                  <td>{assignment.published_material_count}</td>
                  <td>{assignment.start_date} to {assignment.end_date}</td>
                </tr>
              ))}
              {!portal.assignments.length ? (
                <tr><td colSpan={8} className="muted">No active assignments.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Students" description="Unique students in your active assigned classes.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Admission number</th>
                <th>Student</th>
                <th>Class</th>
                <th>Session</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {portal.students.map((student) => (
                <tr key={student.id}>
                  <td>{student.admission_number}</td>
                  <td>{student.full_name}</td>
                  <td>{classLabel(student.class_level, student.arm)}</td>
                  <td>{student.session.name}</td>
                  <td><StatusBadge value={student.status} /></td>
                </tr>
              ))}
              {!portal.students.length ? (
                <tr><td colSpan={5} className="muted">No students are enrolled in your assigned classes.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Timetable" description="Published timetable slots for your assigned subjects.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Day</th>
                <th>Period</th>
                <th>Subject</th>
                <th>Class</th>
                <th>Room</th>
                <th>Version</th>
              </tr>
            </thead>
            <tbody>
              {portal.timetable_slots.map((slot) => (
                <tr key={slot.id}>
                  <td>{dayName(slot.day_of_week)}</td>
                  <td>{slot.period}</td>
                  <td>{slot.subject.name}</td>
                  <td>{classLabel(slot.class_level, slot.arm)}</td>
                  <td>{slot.room || "-"}</td>
                  <td>{slot.timetable.version}</td>
                </tr>
              ))}
              {!portal.timetable_slots.length ? (
                <tr><td colSpan={6} className="muted">No published timetable slots.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Recent attendance sessions" description="Sessions for your assigned classes over the last 14 days.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Subject</th>
                <th>Class</th>
                <th>Present</th>
                <th>Absent</th>
                <th>Late</th>
                <th>Excused</th>
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {portal.attendance.recent_sessions.map((session) => (
                <tr key={session.id}>
                  <td>{session.date}</td>
                  <td>{session.subject.name}</td>
                  <td>{classLabel(session.class_level, session.arm)}</td>
                  <td>{session.attendance.present ?? 0}</td>
                  <td>{session.attendance.absent ?? 0}</td>
                  <td>{session.attendance.late ?? 0}</td>
                  <td>{session.attendance.excused ?? 0}</td>
                  <td>{session.attendance.total}</td>
                </tr>
              ))}
              {!portal.attendance.recent_sessions.length ? (
                <tr><td colSpan={8} className="muted">No recent attendance sessions.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Learning materials" description="Published materials for your assigned subjects.">
        {materialError ? <ErrorBanner message={materialError} /> : null}
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Material</th>
                <th>Subject</th>
                <th>Type</th>
                <th>Details</th>
                <th>Published</th>
              </tr>
            </thead>
            <tbody>
              {portal.materials.map((material) => (
                <tr key={material.id}>
                  <td>
                    {material.title}
                    {material.description ? <div className="muted small">{material.description}</div> : null}
                  </td>
                  <td>{material.subject.name}</td>
                  <td>{material.material_type}</td>
                  <td>
                    {material.material_type === "note" ? material.content : null}
                    {material.material_type === "link" ? (
                      <a href={material.external_url} target="_blank" rel="noreferrer">
                        Open link
                      </a>
                    ) : null}
                    {material.material_type === "file" ? (
                      canDownload && material.has_download ? (
                        <button
                          type="button"
                          className="small-button secondary"
                          disabled={downloadingMaterial === material.id}
                          aria-label={`Download ${material.title}`}
                          onClick={() => void downloadMaterial(material)}
                        >
                          {downloadingMaterial === material.id ? "Downloading..." : "Download"}
                        </button>
                      ) : (
                        <span className="muted">Private file</span>
                      )
                    ) : null}
                  </td>
                  <td>{material.published_at?.slice(0, 10) || "-"}</td>
                </tr>
              ))}
              {!portal.materials.length ? (
                <tr><td colSpan={5} className="muted">No published learning materials.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Announcements" description="Published classroom announcements for your assigned subjects.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Announcement</th>
                <th>Subject</th>
                <th>Classroom</th>
                <th>Published</th>
              </tr>
            </thead>
            <tbody>
              {portal.announcements.map((announcement) => (
                <tr key={announcement.id}>
                  <td>
                    {announcement.title}
                    {announcement.body ? <div className="muted small">{announcement.body}</div> : null}
                  </td>
                  <td>{announcement.subject.name}</td>
                  <td>{announcement.classroom.title}</td>
                  <td>{announcement.published_at?.slice(0, 10) || "-"}</td>
                </tr>
              ))}
              {!portal.announcements.length ? (
                <tr><td colSpan={4} className="muted">No published announcements.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="LMS assignments" description="Published or closed classroom assignments and their submissions.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Assignment</th>
                <th>Subject</th>
                <th>Due</th>
                <th>Status</th>
                <th>Submissions</th>
                <th>Max score</th>
              </tr>
            </thead>
            <tbody>
              {portal.lms_assignments.map((assignment) => (
                <tr key={assignment.id}>
                  <td>
                    {assignment.title}
                    {assignment.description ? <div className="muted small">{assignment.description}</div> : null}
                  </td>
                  <td>{assignment.subject.name}</td>
                  <td>{assignment.due_at?.slice(0, 10) || "-"}</td>
                  <td><StatusBadge value={assignment.is_open ? "open" : assignment.status} /></td>
                  <td>{assignment.submission_count}</td>
                  <td>{assignment.max_score}</td>
                </tr>
              ))}
              {!portal.lms_assignments.length ? (
                <tr><td colSpan={6} className="muted">No published classroom assignments.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Student submissions" description="Recent submissions for classroom assignments in your assigned subjects.">
        {downloadError ? <ErrorBanner message={downloadError} /> : null}
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Student</th>
                <th>Assignment</th>
                <th>Response</th>
                <th>Status</th>
                <th>Submitted</th>
                <th>Late</th>
                <th>Score</th>
                <th>File</th>
                <th>Review</th>
              </tr>
            </thead>
            <tbody>
              {portal.submissions.map((submission) => (
                <tr key={submission.id}>
                  <td>
                    {submission.student.full_name}
                    <div className="muted small">{submission.student.admission_number}</div>
                  </td>
                  <td>
                    {submission.assignment.title}
                    <div className="muted small">{submission.assignment.subject.name}</div>
                  </td>
                  <td>{submission.text_response || (submission.has_file ? "File attached" : "-")}</td>
                  <td><StatusBadge value={submission.status} /></td>
                  <td>{submission.submitted_at?.slice(0, 10) || "-"}</td>
                  <td>{submission.is_late ? "Yes" : "No"}</td>
                  <td>{submission.score ?? "-"} / {submission.assignment.max_score}</td>
                  <td>
                    {submission.has_file ? (
                      <button
                        type="button"
                        className="small-button secondary"
                        disabled={downloadingSubmission === submission.id}
                        onClick={() => void downloadSubmission(submission)}
                      >
                        {downloadingSubmission === submission.id ? "Downloading..." : "Download"}
                      </button>
                    ) : (
                      <span className="muted">-</span>
                    )}
                  </td>
                  <td>
                    {canReview ? (
                      <button
                        type="button"
                        className="small-button"
                        disabled={reviewAction.busy}
                        onClick={() => openReview(submission)}
                      >
                        Review
                      </button>
                    ) : (
                      <span className="muted">-</span>
                    )}
                  </td>
                </tr>
              ))}
              {!portal.submissions.length ? (
                <tr><td colSpan={9} className="muted">No recent student submissions.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      {reviewing ? (
        <Panel
          title={`Review submission - ${reviewing.student.full_name}`}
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
              min="0"
              step="0.01"
            />
            <TextAreaField
              label="Teacher comment"
              value={reviewForm.values.teacherComment}
              onChange={(value) => reviewForm.setField("teacherComment", value)}
            />
            <div className="row-actions">
              <button type="submit" disabled={reviewAction.busy}>
                Save review
              </button>
              <button
                type="button"
                className="secondary"
                disabled={reviewAction.busy}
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

      <Panel title="Discussions" description="Published or locked classroom discussions, reply counts, posts, and staff replies.">
        {discussionError ? <ErrorBanner message={discussionError} /> : null}
        <ErrorBanner message={discussionAction.error} />
        <Notice message={discussionAction.notice} />
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Discussion</th>
                <th>Subject</th>
                <th>Status</th>
                <th>Replies</th>
                <th>Published</th>
                <th>Posts</th>
              </tr>
            </thead>
            <tbody>
              {portal.discussions.map((discussion) => (
                <Fragment key={discussion.id}>
                  <tr>
                    <td>
                      {discussion.title}
                      {discussion.body ? <div className="muted small">{discussion.body}</div> : null}
                    </td>
                    <td>{discussion.subject.name}</td>
                    <td><StatusBadge value={discussion.status} /></td>
                    <td>{discussion.post_count}</td>
                    <td>{discussion.published_at?.slice(0, 10) || "-"}</td>
                    <td>
                      <button
                        type="button"
                        className="small-button secondary"
                        disabled={loadingDiscussion === discussion.id}
                        aria-expanded={discussionDetailId === discussion.id}
                        aria-controls={`discussion-posts-${discussion.id}`}
                        onClick={() => void toggleDiscussionPosts(discussion)}
                      >
                        {loadingDiscussion === discussion.id
                          ? "Loading..."
                          : discussionDetailId === discussion.id
                            ? "Hide posts"
                            : "View posts"}
                      </button>
                    </td>
                  </tr>
                  {discussionDetailId === discussion.id ? (
                    <tr id={`discussion-posts-${discussion.id}`}>
                      <td colSpan={6}>
                        <div className="muted small">Discussion posts</div>
                        {!discussionPosts?.length ? (
                          <div className="muted">No posts recorded.</div>
                        ) : (
                          <dl className="result-list">
                            {discussionPosts.map((post) => (
                              <Fragment key={post.id}>
                                <dt>
                                  {post.author_name}
                                  {post.student ? (
                                    <span className="muted small"> {post.student.admission_number}</span>
                                  ) : null}
                                </dt>
                                  <dd>
                                    {post.body}
                                    {post.is_hidden ? <div><StatusBadge value="hidden" /></div> : null}
                                    {post.created_at ? (
                                      <div className="muted small">{post.created_at.slice(0, 10)}</div>
                                    ) : null}
                                    {canReview ? (
                                      <button
                                        type="button"
                                        className="small-button secondary"
                                        disabled={moderationAction.busy}
                                        aria-label={`${post.is_hidden ? "Unhide" : "Hide"} post by ${post.author_name}`}
                                        onClick={() => void moderatePost(discussion.id, post)}
                                      >
                                        {post.is_hidden ? "Unhide post" : "Hide post"}
                                      </button>
                                    ) : null}
                                  </dd>
                              </Fragment>
                            ))}
                          </dl>
                        )}
                        {canReply && discussion.status === "published" ? (
                          <form className="form" onSubmit={submitDiscussionReply}>
                            <TextAreaField
                              label="Reply"
                              value={replyForm.values.body}
                              onChange={(value) => replyForm.setField("body", value)}
                              required
                            />
                            <button type="submit" disabled={discussionAction.busy}>
                              {discussionAction.busy ? "Posting..." : "Post reply"}
                            </button>
                          </form>
                        ) : null}
                      </td>
                    </tr>
                  ) : null}
                </Fragment>
              ))}
              {!portal.discussions.length ? (
                <tr><td colSpan={6} className="muted">No published discussions.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Quizzes" description="Published or closed quizzes with availability and attempt counts.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Quiz</th>
                <th>Subject</th>
                <th>Status</th>
                <th>Availability</th>
                <th>Questions</th>
                <th>Attempts</th>
              </tr>
            </thead>
            <tbody>
              {portal.quizzes.map((quiz) => (
                <tr key={quiz.id}>
                  <td>
                    {quiz.title}
                    {quiz.instructions ? <div className="muted small">{quiz.instructions}</div> : null}
                  </td>
                  <td>{quiz.subject.name}</td>
                  <td><StatusBadge value={quiz.is_open ? "open" : quiz.status} /></td>
                  <td>{availabilityLabel(quiz.available_from, quiz.available_until)}</td>
                  <td>{quiz.question_count}</td>
                  <td>{quiz.attempt_count}</td>
                </tr>
              ))}
              {!portal.quizzes.length ? (
                <tr><td colSpan={6} className="muted">No published quizzes.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Quiz attempts" description="Recent auto-graded quiz attempts for your assigned subjects.">
        {quizAttemptError ? <ErrorBanner message={quizAttemptError} /> : null}
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Student</th>
                <th>Quiz</th>
                <th>Subject</th>
                <th>Score</th>
                <th>Submitted</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {portal.quiz_attempts.map((attempt) => (
                <Fragment key={attempt.id}>
                  <tr>
                    <td>
                      {attempt.student.full_name}
                      <div className="muted small">{attempt.student.admission_number}</div>
                    </td>
                    <td>
                      {attempt.quiz.title}
                      <div className="muted small">
                        <StatusBadge value={attempt.quiz.is_open ? "open" : attempt.quiz.status} />
                      </div>
                    </td>
                    <td>{attempt.quiz.subject.name}</td>
                    <td>{attempt.score} / {attempt.max_score}</td>
                    <td>{attempt.submitted_at?.slice(0, 10) || "-"}</td>
                    <td>
                      <div className="row-actions">
                        <button
                          type="button"
                          className="small-button secondary"
                          disabled={loadingAttempt === attempt.id}
                          aria-expanded={quizAttemptDetail?.id === attempt.id}
                          aria-controls={`quiz-attempt-${attempt.id}`}
                          onClick={() => void toggleQuizAttempt(attempt)}
                        >
                          {loadingAttempt === attempt.id
                            ? "Loading..."
                            : quizAttemptDetail?.id === attempt.id
                              ? "Hide answers"
                              : "View answers"}
                        </button>
                        {canReview ? (
                          <button
                            type="button"
                            className="small-button"
                            disabled={quizReviewAction.busy}
                            aria-label={`Review score for ${attempt.student.full_name}`}
                            onClick={() => openQuizReview(attempt)}
                          >
                            Review score
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                  {quizAttemptDetail?.id === attempt.id ? (
                    <tr id={`quiz-attempt-${attempt.id}`}>
                      <td colSpan={6}>
                        <div className="muted small">Answer review</div>
                        {!quizAttemptDetail.answers.length ? (
                          <div className="muted">No answers recorded.</div>
                        ) : (
                          <dl className="result-list">
                            {quizAttemptDetail.answers.map((answer) => (
                              <Fragment key={answer.id}>
                                <dt>{answer.question_prompt}</dt>
                                <dd>
                                  {answer.selected_choice_text || "-"} ·{" "}
                                  {answer.is_correct ? "Correct" : "Incorrect"} ·{" "}
                                  {answer.points_awarded} pts
                                </dd>
                              </Fragment>
                            ))}
                          </dl>
                        )}
                      </td>
                    </tr>
                  ) : null}
                </Fragment>
              ))}
              {!portal.quiz_attempts.length ? (
                <tr><td colSpan={6} className="muted">No recent quiz attempts.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      {reviewingAttempt ? (
        <Panel
          title={`Review quiz score - ${reviewingAttempt.student.full_name}`}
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
              <button type="submit" disabled={quizReviewAction.busy}>
                Save quiz score
              </button>
              <button
                type="button"
                className="secondary"
                disabled={quizReviewAction.busy}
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
    </div>
  );
}
