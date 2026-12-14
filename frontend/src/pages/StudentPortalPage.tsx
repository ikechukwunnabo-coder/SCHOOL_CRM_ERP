import { Fragment, useEffect, useState } from "react";
import { apiFetch, apiFetchBlob, saveBlob } from "../api/client";
import { EmptyState, ErrorBanner, LoadingState, PageHeading, StatusBadge } from "../components/Feedback";
import { Panel } from "../components/Panel";

type Student = {
  id: string;
  admission_number: string;
  first_name: string;
  last_name: string;
  full_name: string;
  status: string;
  gender: string;
  date_of_birth: string;
  admission_date: string;
  institution_id: string;
  campus: { id: string; name: string; code: string } | null;
};

type Enrolment = {
  id: string;
  status: string;
  session: { id: string; name: string; code: string };
  class_level: { id: string; name: string; code: string };
  arm: { id: string; name: string; code: string } | null;
};

type Subject = {
  id: string;
  subject: { id: string; name: string; code: string };
  is_compulsory: boolean;
};

type TimetableSlot = {
  id: string;
  day_of_week: number;
  period: number;
  subject: { id: string; name: string; code: string };
  teacher: string;
  room: string;
  recurrence: string;
};

type Timetable = {
  id: string;
  version: number;
  status: string;
  published_at: string | null;
  slots: TimetableSlot[];
};

type AttendanceSummary = Record<string, number> & { total: number };

type RecentAttendance = {
  id: string;
  date: string;
  status: string;
  class_level: string;
  arm: string | null;
  subject: string;
};

type Term = { id: string; name: string; code: string };

type Result = {
  id: string;
  subject: { id: string; name: string; code: string };
  session: { id: string; name: string; code: string };
  term: Term | null;
  total_score: string | null;
  grade: string;
  remark: string;
  status: string;
  published_at: string | null;
};

type ReportCard = {
  id: string;
  reference: string;
  version: number;
  status: string;
  session: { id: string; name: string; code: string };
  term: Term | null;
  published_at: string | null;
  has_download: boolean;
};

type LearningMaterial = {
  id: string;
  title: string;
  description: string;
  material_type: string;
  classroom: { id: string; title: string };
  subject: { id: string; name: string; code: string };
  content: string;
  external_url: string;
  published_at: string | null;
  has_download: boolean;
  download_path: string | null;
};

type Announcement = {
  id: string;
  title: string;
  body: string;
  classroom: { id: string; title: string };
  subject: { id: string; name: string; code: string };
  published_at: string | null;
};

type Discussion = {
  id: string;
  title: string;
  body: string;
  status: string;
  classroom: { id: string; title: string };
  subject: { id: string; name: string; code: string };
  published_at: string | null;
  post_count: number;
};

type DiscussionPost = {
  id: string;
  body: string;
  author_name: string;
  student: { id: string; admission_number: string; full_name: string } | null;
  created_at: string;
};

type AssignmentSubmission = {
  id: string;
  status: string;
  text_response: string;
  has_file: boolean;
  filename: string;
  submitted_at: string | null;
  score: string | null;
  teacher_comment: string;
  graded_at: string | null;
};

type Assignment = {
  id: string;
  title: string;
  description: string;
  instructions: string;
  classroom: { id: string; title: string };
  subject: { id: string; name: string; code: string };
  due_at: string | null;
  max_score: number;
  is_open: boolean;
  published_at: string | null;
  submission: AssignmentSubmission | null;
};

type QuizChoice = {
  id: string;
  text: string;
  order: number;
};

type QuizQuestion = {
  id: string;
  prompt: string;
  points: number;
  order: number;
  choices: QuizChoice[];
};

type QuizAttemptAnswer = {
  question: string;
  selected_choice: string;
  selected_choice_text: string;
  is_correct: boolean;
  points_awarded: number;
};

type QuizAttempt = {
  id: string;
  score: number;
  max_score: number;
  submitted_at: string | null;
  answers: QuizAttemptAnswer[];
};

type Quiz = {
  id: string;
  title: string;
  instructions: string;
  status: string;
  classroom: { id: string; title: string };
  subject: { id: string; name: string; code: string };
  available_from: string | null;
  available_until: string | null;
  is_open: boolean;
  published_at: string | null;
  closed_at: string | null;
  max_score: number;
  question_count: number;
  questions: QuizQuestion[];
  attempt: QuizAttempt | null;
};

type StudentPortalPayload = {
  student: Student;
  academic_history: Enrolment[];
  current_enrolment: Enrolment | null;
  subjects: Subject[];
  timetable: Timetable | null;
  attendance: { summary: AttendanceSummary; recent: RecentAttendance[] };
  results: Result[];
  report_cards: ReportCard[];
  materials: LearningMaterial[];
  announcements: Announcement[];
  discussions: Discussion[];
  quizzes: Quiz[];
  assignments: Assignment[];
};

function classLabel(enrolment: Enrolment | null): string {
  if (!enrolment) return "Not enrolled";
  return [enrolment.class_level.name, enrolment.arm?.name].filter(Boolean).join(" - ");
}

function termLabel(term: Term | null): string {
  return term?.name || "Session";
}

function quizAvailabilityLabel(quiz: Quiz): string {
  if (!quiz.available_from && !quiz.available_until) return "";
  const start = quiz.available_from ? quiz.available_from.slice(0, 10) : "Start";
  const end = quiz.available_until ? quiz.available_until.slice(0, 10) : "No end";
  return `${start} - ${end}`;
}

export function StudentPortalPage() {
  const [portal, setPortal] = useState<StudentPortalPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState<string | null>(null);
  const [downloadingMaterial, setDownloadingMaterial] = useState<string | null>(null);
  const [downloadingSubmission, setDownloadingSubmission] = useState<string | null>(null);
  const [selectedAssignment, setSelectedAssignment] = useState<Assignment | null>(null);
  const [responseText, setResponseText] = useState("");
  const [submissionFile, setSubmissionFile] = useState<File | null>(null);
  const [submitBusy, setSubmitBusy] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitNotice, setSubmitNotice] = useState<string | null>(null);
  const [selectedDiscussion, setSelectedDiscussion] = useState<Discussion | null>(null);
  const [discussionPosts, setDiscussionPosts] = useState<DiscussionPost[]>([]);
  const [discussionBody, setDiscussionBody] = useState("");
  const [discussionBusy, setDiscussionBusy] = useState(false);
  const [discussionError, setDiscussionError] = useState<string | null>(null);
  const [discussionNotice, setDiscussionNotice] = useState<string | null>(null);
  const [selectedQuiz, setSelectedQuiz] = useState<Quiz | null>(null);
  const [quizAnswers, setQuizAnswers] = useState<Record<string, string>>({});
  const [quizBusy, setQuizBusy] = useState(false);
  const [quizError, setQuizError] = useState<string | null>(null);
  const [quizNotice, setQuizNotice] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<StudentPortalPayload>("/portal/student/")
      .then(setPortal)
      .catch((cause: Error) => setError(cause.message));
  }, []);

  const download = async (card: ReportCard) => {
    setDownloading(card.id);
    setDownloadError(null);
    try {
      const file = await apiFetchBlob(
        `/portal/student/report-cards/${card.id}/download/`,
        `${card.reference}-v${card.version}.pdf`,
      );
      saveBlob(file.blob, file.filename);
    } catch (cause) {
      setDownloadError(cause instanceof Error ? cause.message : "Download failed.");
    } finally {
      setDownloading(null);
    }
  };

  const downloadMaterial = async (material: LearningMaterial) => {
    if (!material.download_path) return;
    setDownloadingMaterial(material.id);
    setDownloadError(null);
    try {
      const file = await apiFetchBlob(
        material.download_path,
        `${material.title}.pdf`,
      );
      saveBlob(file.blob, file.filename);
    } catch (cause) {
      setDownloadError(cause instanceof Error ? cause.message : "Download failed.");
    } finally {
      setDownloadingMaterial(null);
    }
  };

  const downloadSubmission = async (submission: AssignmentSubmission) => {
    setDownloadingSubmission(submission.id);
    setDownloadError(null);
    try {
      const file = await apiFetchBlob(
        `/portal/student/submissions/${submission.id}/download/`,
        submission.filename || "submission",
      );
      saveBlob(file.blob, file.filename);
    } catch (cause) {
      setDownloadError(cause instanceof Error ? cause.message : "Download failed.");
    } finally {
      setDownloadingSubmission(null);
    }
  };

  const submitAssignment = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedAssignment) return;
    setSubmitBusy(true);
    setSubmitError(null);
    setSubmitNotice(null);
    const body = new FormData();
    if (responseText.trim()) body.set("text_response", responseText.trim());
    if (submissionFile) body.set("file", submissionFile);
    try {
      await apiFetch<unknown>(
        `/portal/student/assignments/${selectedAssignment.id}/submit/`,
        { method: "POST", body },
      );
      const updated = await apiFetch<StudentPortalPayload>("/portal/student/");
      setPortal(updated);
      setSelectedAssignment(
        updated.assignments.find((item) => item.id === selectedAssignment.id) || null,
      );
      setResponseText("");
      setSubmissionFile(null);
      setSubmitNotice("Submission saved.");
    } catch (cause) {
      setSubmitError(cause instanceof Error ? cause.message : "Submission failed.");
    } finally {
      setSubmitBusy(false);
    }
  };

  const openDiscussion = async (discussion: Discussion) => {
    setSelectedDiscussion(discussion);
    setDiscussionError(null);
    setDiscussionNotice(null);
    setDiscussionBody("");
    setDiscussionBusy(true);
    try {
      const posts = await apiFetch<DiscussionPost[]>(
        `/portal/student/discussions/${discussion.id}/posts/`,
      );
      setDiscussionPosts(posts);
    } catch (cause) {
      setDiscussionError(cause instanceof Error ? cause.message : "Discussion failed to load.");
    } finally {
      setDiscussionBusy(false);
    }
  };

  const replyToDiscussion = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedDiscussion || !discussionBody.trim()) return;
    setDiscussionBusy(true);
    setDiscussionError(null);
    setDiscussionNotice(null);
    try {
      await apiFetch<DiscussionPost>(
        `/portal/student/discussions/${selectedDiscussion.id}/reply/`,
        { method: "POST", body: JSON.stringify({ body: discussionBody.trim() }) },
      );
      const [posts, updated] = await Promise.all([
        apiFetch<DiscussionPost[]>(
          `/portal/student/discussions/${selectedDiscussion.id}/posts/`,
        ),
        apiFetch<StudentPortalPayload>("/portal/student/"),
      ]);
      setDiscussionPosts(posts);
      setPortal(updated);
      setDiscussionBody("");
      setDiscussionNotice("Reply posted.");
    } catch (cause) {
      setDiscussionError(cause instanceof Error ? cause.message : "Reply failed.");
    } finally {
      setDiscussionBusy(false);
    }
  };

  const openQuiz = (quiz: Quiz) => {
    setSelectedQuiz(quiz);
    setQuizAnswers({});
    setQuizError(null);
    setQuizNotice(null);
  };

  const submitQuiz = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedQuiz || selectedQuiz.attempt) return;
    if (!selectedQuiz.is_open) {
      setQuizError("This quiz is not currently open.");
      return;
    }
    if (!selectedQuiz.questions.every((question) => quizAnswers[question.id])) {
      setQuizError("Answer every question before submitting.");
      return;
    }
    setQuizBusy(true);
    setQuizError(null);
    setQuizNotice(null);
    try {
      await apiFetch<QuizAttempt>(
        `/portal/student/quizzes/${selectedQuiz.id}/submit/`,
        {
          method: "POST",
          body: JSON.stringify({
            answers: selectedQuiz.questions.map((question) => ({
              question: question.id,
              choice: quizAnswers[question.id],
            })),
          }),
        },
      );
      const updated = await apiFetch<StudentPortalPayload>("/portal/student/");
      setPortal(updated);
      setSelectedQuiz(
        updated.quizzes.find((quiz) => quiz.id === selectedQuiz.id) || null,
      );
      setQuizAnswers({});
      setQuizNotice("Quiz submitted and scored.");
    } catch (cause) {
      setQuizError(cause instanceof Error ? cause.message : "Quiz submission failed.");
    } finally {
      setQuizBusy(false);
    }
  };

  const quizComplete =
    selectedQuiz?.questions.every((question) => quizAnswers[question.id]) ?? false;

  if (error) return <ErrorBanner message={error} />;
  if (!portal) return <LoadingState label="Loading student portal..." />;

  return (
    <div className="page-stack">
      <PageHeading
        title="Student portal"
        description="Your profile, class, subjects, announcements, discussions, learning materials, assignments, timetable, attendance, results, and report cards."
      />
      {downloadError ? <ErrorBanner message={downloadError} /> : null}

      <Panel title={`${portal.student.full_name} - ${portal.student.admission_number}`} description="Student profile">
        <dl className="result-list">
          <dt>Status</dt>
          <dd><StatusBadge value={portal.student.status} /></dd>
          <dt>Class</dt>
          <dd>{classLabel(portal.current_enrolment)}</dd>
          <dt>Session</dt>
          <dd>{portal.current_enrolment?.session.name || "-"}</dd>
          <dt>Campus</dt>
          <dd>{portal.student.campus?.name || "-"}</dd>
          <dt>Date of birth</dt>
          <dd>{portal.student.date_of_birth}</dd>
          <dt>Admission date</dt>
          <dd>{portal.student.admission_date}</dd>
        </dl>
      </Panel>

      <div className="grid">
        <Panel title="Attendance summary">
          <dl className="result-list">
            {Object.entries(portal.attendance.summary)
              .filter(([key]) => key !== "total")
              .map(([key, value]) => (
                <Fragment key={key}>
                  <dt>{key.replace(/_/g, " ")}</dt>
                  <dd>{value}</dd>
                </Fragment>
              ))}
            <dt>total</dt>
            <dd>{portal.attendance.summary.total}</dd>
          </dl>
        </Panel>
        <Panel title="Academic history">
          {!portal.academic_history.length ? (
            <EmptyState>No enrolment history is available.</EmptyState>
          ) : (
            <dl className="result-list">
              {portal.academic_history.map((enrolment) => (
                <Fragment key={enrolment.id}>
                  <dt>{enrolment.session.name}</dt>
                  <dd>
                    {classLabel(enrolment)} <StatusBadge value={enrolment.status} />
                  </dd>
                </Fragment>
              ))}
            </dl>
          )}
        </Panel>
      </div>

      <Panel title="Subjects" description="Subjects offered for the current class.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Code</th>
                <th>Subject</th>
                <th>Compulsory</th>
              </tr>
            </thead>
            <tbody>
              {portal.subjects.map((offering) => (
                <tr key={offering.id}>
                  <td>{offering.subject.code}</td>
                  <td>{offering.subject.name}</td>
                  <td>{offering.is_compulsory ? "Yes" : "No"}</td>
                </tr>
              ))}
              {!portal.subjects.length ? (
                <tr><td colSpan={3} className="muted">No subjects are listed.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Announcements" description="Published classroom notices for your current subjects.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Notice</th>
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
                    <div className="muted small">{announcement.body}</div>
                  </td>
                  <td>{announcement.subject.name}</td>
                  <td>{announcement.classroom.title}</td>
                  <td>{announcement.published_at?.slice(0, 16).replace("T", " ") || "-"}</td>
                </tr>
              ))}
              {!portal.announcements.length ? (
                <tr><td colSpan={4} className="muted">No published announcements.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Discussions" description="Published class discussion threads for your current subjects.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Thread</th>
                <th>Subject</th>
                <th>Classroom</th>
                <th>Posts</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {portal.discussions.map((discussion) => (
                <tr key={discussion.id}>
                  <td>
                    {discussion.title}
                    {discussion.body ? <div className="muted small">{discussion.body}</div> : null}
                  </td>
                  <td>{discussion.subject.name}</td>
                  <td>{discussion.classroom.title}</td>
                  <td>{discussion.post_count}</td>
                  <td><StatusBadge value={discussion.status} /></td>
                  <td>
                    <button
                      type="button"
                      className="small-button"
                      disabled={discussionBusy && selectedDiscussion?.id === discussion.id}
                      onClick={() => void openDiscussion(discussion)}
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}
              {!portal.discussions.length ? (
                <tr><td colSpan={6} className="muted">No published discussions.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      {selectedDiscussion ? (
        <Panel
          title={`Discussion - ${selectedDiscussion.title}`}
          description={`${selectedDiscussion.subject.name} - ${selectedDiscussion.classroom.title}`}
        >
          {discussionError ? <ErrorBanner message={discussionError} /> : null}
          {discussionNotice ? <p className="muted">{discussionNotice}</p> : null}
          {discussionBusy && !discussionPosts.length ? (
            <LoadingState label="Loading discussion posts..." />
          ) : (
            <dl className="result-list">
              {discussionPosts.map((post) => (
                <Fragment key={post.id}>
                  <dt>{post.student?.full_name || post.author_name}</dt>
                  <dd>
                    {post.body}
                    <div className="muted small">
                      {post.created_at.slice(0, 16).replace("T", " ")}
                    </div>
                  </dd>
                </Fragment>
              ))}
              {!discussionPosts.length ? <dt>No replies yet.</dt> : null}
            </dl>
          )}
          {selectedDiscussion.status === "locked" ? (
            <p className="muted">This discussion is locked. New replies are closed.</p>
          ) : (
            <form className="form" onSubmit={replyToDiscussion}>
              <label>
                Reply
                <textarea
                  value={discussionBody}
                  onChange={(event) => setDiscussionBody(event.target.value)}
                  rows={4}
                  required
                />
              </label>
              <div className="row-actions">
                <button type="submit" disabled={discussionBusy || !discussionBody.trim()}>
                  {discussionBusy ? "Posting..." : "Post reply"}
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={discussionBusy}
                  onClick={() => {
                    setSelectedDiscussion(null);
                    setDiscussionPosts([]);
                    setDiscussionBody("");
                    setDiscussionError(null);
                    setDiscussionNotice(null);
                  }}
                >
                  Close
                </button>
              </div>
            </form>
          )}
        </Panel>
      ) : null}

      <Panel title="Quizzes" description="Published single-choice quizzes for your current subjects.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Quiz</th>
                <th>Subject</th>
                <th>Questions</th>
                <th>Max score</th>
                <th>Score</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {portal.quizzes.map((quiz) => (
                <tr key={quiz.id}>
                  <td>
                    {quiz.title}
                    {quiz.instructions ? <div className="muted small">{quiz.instructions}</div> : null}
                    {quizAvailabilityLabel(quiz) ? (
                      <div className="muted small">{quizAvailabilityLabel(quiz)}</div>
                    ) : null}
                  </td>
                  <td>{quiz.subject.name}</td>
                  <td>{quiz.question_count}</td>
                  <td>{quiz.max_score}</td>
                  <td>{quiz.attempt ? `${quiz.attempt.score} / ${quiz.attempt.max_score}` : "-"}</td>
                  <td><StatusBadge value={quiz.is_open ? "open" : quiz.status} /></td>
                  <td>
                    <button type="button" className="small-button" onClick={() => openQuiz(quiz)}>
                      {quiz.attempt ? "Review" : "Open"}
                    </button>
                  </td>
                </tr>
              ))}
              {!portal.quizzes.length ? (
                <tr><td colSpan={7} className="muted">No published quizzes.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      {selectedQuiz ? (
        <Panel
          title={`Quiz - ${selectedQuiz.title}`}
          description={`${selectedQuiz.subject.name} - ${selectedQuiz.classroom.title}`}
        >
          {quizError ? <ErrorBanner message={quizError} /> : null}
          {quizNotice ? <p className="muted">{quizNotice}</p> : null}
          {selectedQuiz.attempt ? (
            <>
              <p>
                Score: <strong>{selectedQuiz.attempt.score} / {selectedQuiz.attempt.max_score}</strong>
              </p>
              <dl className="result-list">
                {selectedQuiz.questions.map((question) => {
                  const answer = selectedQuiz.attempt?.answers.find(
                    (item) => item.question === question.id,
                  );
                  return (
                    <Fragment key={question.id}>
                      <dt>{question.prompt}</dt>
                      <dd>
                        {answer?.selected_choice_text || "No answer"} -{" "}
                        {answer?.is_correct ? "Correct" : "Incorrect"}
                      </dd>
                    </Fragment>
                  );
                })}
              </dl>
              <button type="button" className="secondary" onClick={() => setSelectedQuiz(null)}>
                Close
              </button>
            </>
          ) : !selectedQuiz.is_open ? (
            <>
              <p className="muted">
                {selectedQuiz.status === "closed"
                  ? "This quiz is closed and no attempt was submitted."
                  : "This quiz is not currently open."}
              </p>
              {quizAvailabilityLabel(selectedQuiz) ? (
                <p className="muted small">Availability: {quizAvailabilityLabel(selectedQuiz)}</p>
              ) : null}
              <button type="button" className="secondary" onClick={() => setSelectedQuiz(null)}>
                Close
              </button>
            </>
          ) : (
            <form className="form" onSubmit={submitQuiz}>
              {selectedQuiz.questions.map((question) => (
                <fieldset key={question.id}>
                  <legend>{question.prompt} ({question.points} points)</legend>
                  {question.choices.map((choice) => (
                    <label key={choice.id}>
                      <input
                        type="radio"
                        name={`quiz-${question.id}`}
                        checked={quizAnswers[question.id] === choice.id}
                        onChange={() =>
                          setQuizAnswers((current) => ({
                            ...current,
                            [question.id]: choice.id,
                          }))
                        }
                      />
                      {choice.text}
                    </label>
                  ))}
                </fieldset>
              ))}
              <div className="row-actions">
                <button type="submit" disabled={quizBusy || !quizComplete}>
                  {quizBusy ? "Submitting..." : "Submit quiz"}
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={quizBusy}
                  onClick={() => {
                    setSelectedQuiz(null);
                    setQuizAnswers({});
                    setQuizError(null);
                    setQuizNotice(null);
                  }}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </Panel>
      ) : null}

      <Panel title="Learning materials" description="Published classroom notes, links, and files for your current subjects.">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Material</th>
                <th>Subject</th>
                <th>Type</th>
                <th>Details</th>
                <th>Action</th>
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
                    {material.material_type === "file" ? <span className="muted">Private file</span> : null}
                  </td>
                  <td>
                    {material.has_download ? (
                      <button
                        type="button"
                        className="small-button"
                        disabled={downloadingMaterial === material.id}
                        onClick={() => void downloadMaterial(material)}
                      >
                        {downloadingMaterial === material.id ? "Downloading..." : "Download"}
                      </button>
                    ) : (
                      <span className="muted">No file</span>
                    )}
                  </td>
                </tr>
              ))}
              {!portal.materials.length ? (
                <tr><td colSpan={5} className="muted">No published learning materials.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Assignments" description="Published assignments for your current subjects. Submit text, a private file, or both.">
        {submitError ? <ErrorBanner message={submitError} /> : null}
        {submitNotice ? <p className="muted">{submitNotice}</p> : null}
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Assignment</th>
                <th>Subject</th>
                <th>Due</th>
                <th>Availability</th>
                <th>Submission</th>
                <th>Score</th>
                <th>Feedback</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {portal.assignments.map((assignment) => {
                const submission = assignment.submission;
                return (
                  <tr key={assignment.id}>
                    <td>
                      {assignment.title}
                      {assignment.description ? <div className="muted small">{assignment.description}</div> : null}
                    </td>
                    <td>{assignment.subject.name}</td>
                    <td>{assignment.due_at?.slice(0, 16).replace("T", " ") || "-"}</td>
                    <td>{assignment.is_open ? "Open" : "Closed"}</td>
                    <td>{submission?.status || "Not submitted"}</td>
                    <td>{submission?.score ?? "-"}</td>
                    <td>{submission?.teacher_comment || "-"}</td>
                    <td>
                      <div className="row-actions">
                        <button
                          type="button"
                          className="small-button"
                          onClick={() => {
                            setSelectedAssignment(assignment);
                            setSubmitError(null);
                            setSubmitNotice(null);
                          }}
                        >
                          {submission ? "Update" : "Submit"}
                        </button>
                        {submission?.has_file ? (
                          <button
                            type="button"
                            className="small-button secondary"
                            disabled={downloadingSubmission === submission.id}
                            onClick={() => void downloadSubmission(submission)}
                          >
                            {downloadingSubmission === submission.id ? "Downloading..." : "My file"}
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                );
              })}
              {!portal.assignments.length ? (
                <tr><td colSpan={8} className="muted">No published assignments.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      {selectedAssignment ? (
        <Panel
          title={`Submit - ${selectedAssignment.title}`}
          description={selectedAssignment.instructions || "Provide a text response and/or a private file."}
        >
          {selectedAssignment.submission ? (
            <dl className="result-list">
              <dt>Status</dt>
              <dd><StatusBadge value={selectedAssignment.submission.status} /></dd>
              <dt>Submitted</dt>
              <dd>{selectedAssignment.submission.submitted_at?.slice(0, 16).replace("T", " ") || "-"}</dd>
              <dt>Teacher comment</dt>
              <dd>{selectedAssignment.submission.teacher_comment || "-"}</dd>
            </dl>
          ) : null}
          <form className="form" onSubmit={submitAssignment}>
            <label>
              Text response
              <textarea
                value={responseText}
                onChange={(event) => setResponseText(event.target.value)}
                rows={5}
              />
            </label>
            <label>
              Private file
              <input
                type="file"
                onChange={(event) => setSubmissionFile(event.target.files?.[0] || null)}
              />
            </label>
            <div className="row-actions">
              <button type="submit" disabled={submitBusy}>
                {submitBusy ? "Saving..." : "Save submission"}
              </button>
              <button
                type="button"
                className="secondary"
                disabled={submitBusy}
                onClick={() => {
                  setSelectedAssignment(null);
                  setResponseText("");
                  setSubmissionFile(null);
                  setSubmitError(null);
                }}
              >
                Close
              </button>
            </div>
          </form>
        </Panel>
      ) : null}

      <Panel title="Timetable" description="The latest published timetable for your class.">
        {!portal.timetable ? (
          <EmptyState>No published timetable is available.</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Day</th>
                  <th>Period</th>
                  <th>Subject</th>
                  <th>Teacher</th>
                  <th>Room</th>
                </tr>
              </thead>
              <tbody>
                {portal.timetable.slots.map((slot) => (
                  <tr key={slot.id}>
                    <td>{slot.day_of_week}</td>
                    <td>{slot.period}</td>
                    <td>{slot.subject.name}</td>
                    <td>{slot.teacher || "-"}</td>
                    <td>{slot.room || "-"}</td>
                  </tr>
                ))}
                {!portal.timetable.slots.length ? (
                  <tr><td colSpan={5} className="muted">No timetable slots are listed.</td></tr>
                ) : null}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel title="Recent attendance">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Status</th>
                <th>Class</th>
                <th>Subject</th>
              </tr>
            </thead>
            <tbody>
              {portal.attendance.recent.map((record) => (
                <tr key={record.id}>
                  <td>{record.date}</td>
                  <td><StatusBadge value={record.status} /></td>
                  <td>{[record.class_level, record.arm].filter(Boolean).join(" - ")}</td>
                  <td>{record.subject}</td>
                </tr>
              ))}
              {!portal.attendance.recent.length ? (
                <tr><td colSpan={4} className="muted">No attendance records.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Published results">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Subject</th>
                <th>Session</th>
                <th>Term</th>
                <th>Score</th>
                <th>Grade</th>
                <th>Published</th>
              </tr>
            </thead>
            <tbody>
              {portal.results.map((result) => (
                <tr key={result.id}>
                  <td>{result.subject.name}</td>
                  <td>{result.session.name}</td>
                  <td>{termLabel(result.term)}</td>
                  <td>{result.total_score ?? "-"}</td>
                  <td>{result.grade || "-"}</td>
                  <td>{result.published_at?.slice(0, 10) || "-"}</td>
                </tr>
              ))}
              {!portal.results.length ? (
                <tr><td colSpan={6} className="muted">No published results.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel title="Report cards">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Reference</th>
                <th>Session</th>
                <th>Term</th>
                <th>Version</th>
                <th>Published</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {portal.report_cards.map((card) => (
                <tr key={card.id}>
                  <td>{card.reference}</td>
                  <td>{card.session.name}</td>
                  <td>{termLabel(card.term)}</td>
                  <td>{card.version}</td>
                  <td>{card.published_at?.slice(0, 10) || "-"}</td>
                  <td>
                    {card.has_download ? (
                      <button
                        type="button"
                        className="small-button"
                        disabled={downloading === card.id}
                        onClick={() => void download(card)}
                      >
                        {downloading === card.id ? "Downloading..." : "Download PDF"}
                      </button>
                    ) : (
                      <span className="muted">File unavailable</span>
                    )}
                  </td>
                </tr>
              ))}
              {!portal.report_cards.length ? (
                <tr><td colSpan={6} className="muted">No published report cards.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
