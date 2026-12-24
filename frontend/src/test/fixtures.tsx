import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import App from "../App";
import { AuthProvider, type RoleAssignment, type User } from "../auth/AuthContext";

export type FetchResponses = Record<string, unknown>;

function role(name: string): RoleAssignment {
  return {
    role: name,
    role_id: `role-${name}`,
    is_system: true,
    scope_type: "institution",
    scope_ref_id: null,
    institution_id: "inst-1",
  };
}

function makeUser(roleName: string): User {
  return {
    id: "user-1",
    email: `${roleName.toLowerCase().replace(/[^a-z]+/g, "-")}@school.test`,
    first_name: "Test",
    last_name: "User",
    institution: "inst-1",
    campus: "campus-1",
    is_staff: false,
    is_active: true,
    roles: [role(roleName)],
  };
}

export const ADMIN_USER = makeUser("Institution Administrator");
export const TEACHER_USER = makeUser("Subject Teacher");
export const EXAM_OFFICER_USER = makeUser("Examination Officer");
export const REGISTRAR_USER = makeUser("Registrar/Admissions");
export const PARENT_USER = makeUser("Parent/Guardian");
export const STUDENT_USER = makeUser("Student");

export function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function paginated<T>(results: T[]) {
  return { count: results.length, next: null, previous: null, results };
}

export const SESSION = { id: "session-1", name: "2026/2027", code: "2026", start_date: "2026-09-01", end_date: "2027-06-30", is_closed: false };
export const TERM = { id: "term-1", session: "session-1", name: "First term", code: "T1", start_date: "2026-09-01", end_date: "2026-12-18", is_closed: false };
export const CLASS_LEVEL = { id: "class-1", name: "Grade 10", code: "G10" };
export const SUBJECT = { id: "subject-1", name: "Mathematics", code: "MTH" };
export const OFFERING = { id: "offering-1", session: "session-1", term: "term-1", class_level: "class-1", subject: "subject-1" };
export const EMPLOYEE = { id: "employee-1", employee_number: "EMP-1", first_name: "Ada", last_name: "Lovelace" };
export const STUDENT = { id: "student-1", admission_number: "STU-1", first_name: "Grace", last_name: "Hopper" };
export const COMPONENT = { id: "component-1", scheme: "scheme-1", code: "CA", name: "Continuous assessment", max_marks: "40", weight: "40" };
export const SCHEME = { id: "scheme-1", name: "Grade 10 scheme", code: "G10-2026" };
export const RESULT = {
  id: "result-1",
  student: "student-1",
  offering: "offering-1",
  scheme: "scheme-1",
  total_score: "72.00",
  grade: "B",
  status: "submitted",
  component_scores: { CA: "32" },
};
export const REPORT_CARD = { id: "card-1", reference: "RC-2026-1", student: "student-1", session: "session-1", term: "term-1", version: 1, status: "published", published_at: "2026-11-01" };
export const LMS_CLASSROOM = { id: "classroom-1", offering: "offering-1", offering_label: "Mathematics - Grade 10", title: "Mathematics classroom", description: "Class resources", status: "published", published_at: "2026-11-01T09:00:00Z" };
export const LMS_MATERIAL = { id: "material-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: SUBJECT, title: "Fractions handout", description: "Week one", material_type: "file", filename: "fractions.pdf", has_file: true, external_url: "", content: "", status: "published", published_at: "2026-11-01T09:00:00Z" };
export const LMS_ANNOUNCEMENT = { id: "announcement-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: SUBJECT, title: "Bring textbooks", body: "Bring your textbooks tomorrow.", status: "published", published_at: "2026-11-01T09:00:00Z" };
export const LMS_DISCUSSION = { id: "discussion-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: SUBJECT, title: "Chapter 1 discussion", body: "Which method did you use?", status: "published", published_at: "2026-11-01T10:00:00Z", post_count: 1 };
export const LMS_DISCUSSION_POST = { id: "post-1", thread: "discussion-1", campus: null, student: { id: "student-2", admission_number: "ADM-2", full_name: "Alan Turing" }, author: "user-2", author_name: "Alan Turing", body: "I used equivalent fractions.", is_hidden: false, created_at: "2026-11-01T11:00:00Z", updated_at: "2026-11-01T11:00:00Z" };
export const LMS_QUIZ = { id: "quiz-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: SUBJECT, title: "Fractions quiz", instructions: "Choose one answer per question.", status: "published", available_from: null, available_until: null, published_at: "2026-11-03T09:00:00Z", closed_at: null, question_count: 1, attempt_count: 1, max_score: 2 };
export const LMS_QUIZ_QUESTION = { id: "question-1", quiz: "quiz-1", quiz_title: "Fractions quiz", campus: null, prompt: "What is 2 + 3?", points: 2, order: 1, choices: [{ id: "choice-1", question: "question-1", text: "4", is_correct: false, order: 1 }, { id: "choice-2", question: "question-1", text: "5", is_correct: true, order: 2 }] };
export const LMS_QUIZ_ATTEMPT = { id: "attempt-1", quiz: "quiz-1", quiz_title: "Fractions quiz", student: { id: "student-1", admission_number: "STU-1", full_name: "Grace Hopper" }, score: 2, max_score: 2, submitted_at: "2026-11-04T09:00:00Z", answers: [{ id: "answer-1", question: "question-1", question_prompt: "What is 2 + 3?", selected_choice: "choice-2", selected_choice_text: "5", is_correct: true, points_awarded: 2 }] };
export const LMS_ASSIGNMENT = { id: "assignment-2", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: SUBJECT, title: "Fractions worksheet", description: "Complete all questions", instructions: "Show your workings.", due_at: "2026-12-20T12:00:00Z", max_score: 20, status: "published", is_open: true, published_at: "2026-11-02T09:00:00Z", submission_count: 1, graded_count: 1 };
export const LMS_SUBMISSION = { id: "submission-1", assignment: "assignment-2", assignment_title: "Fractions worksheet", student: { id: "student-1", admission_number: "STU-1", full_name: "Grace Hopper" }, status: "graded", text_response: "My answers", has_file: true, filename: "answers.pdf", is_late: false, submitted_at: "2026-12-10T10:00:00Z", score: "18.00", teacher_comment: "Well done.", graded_by_name: "Ada Lovelace", graded_at: "2026-12-11T10:00:00Z" };
export const TRANSCRIPT_REQUEST = { id: "request-1", student: "student-1", purpose: "University application", requested_kind: "official", status: "approved", decision_reason: "" };
export const TRANSCRIPT = { id: "transcript-1", reference_number: "TR-2026-1", student: "student-1", version: 1, kind: "official", status: "issued", issued_to: "Grace Hopper" };
export const PARENT_PORTAL = {
  guardian: {
    id: "guardian-1",
    full_name: "Ada Parent",
    first_name: "Ada",
    last_name: "Parent",
    phone: "08000000000",
    email: "parent@school.test",
    institution_id: "inst-1",
  },
  children: [
    {
      student: {
        id: "student-1",
        admission_number: "STU-1",
        first_name: "Grace",
        last_name: "Hopper",
        full_name: "Grace Hopper",
        status: "active",
        gender: "female",
        date_of_birth: "2010-01-01",
        admission_date: "2026-09-01",
        institution_id: "inst-1",
        campus: { id: "campus-1", name: "Main Campus", code: "MAIN" },
      },
      relationship: {
        relationship: "Mother",
        is_primary: true,
        financial_responsibility: true,
        authorized_pickup: true,
      },
      current_enrolment: {
        id: "enrolment-1",
        status: "active",
        session: { id: "session-1", name: "2026/2027", code: "2026" },
        class_level: { id: "class-1", name: "Grade 10", code: "G10" },
        arm: { id: "arm-1", name: "A", code: "A" },
      },
      attendance: { present: 1, absent: 0, late: 0, excused: 0, total: 1 },
      outstanding_balance: "500.00",
    },
  ],
};
export const PARENT_CHILD = {
  guardian: PARENT_PORTAL.guardian,
  student: PARENT_PORTAL.children[0].student,
  relationship: PARENT_PORTAL.children[0].relationship,
  current_enrolment: PARENT_PORTAL.children[0].current_enrolment,
  attendance: {
    summary: PARENT_PORTAL.children[0].attendance,
    recent: [{
      id: "record-1",
      date: "2026-02-02",
      status: "present",
      class_level: "Grade 10",
      arm: "A",
      subject: "Mathematics",
    }],
  },
  invoices: [{
    id: "invoice-1",
    invoice_number: "INV-1",
    currency: "NGN",
    total_amount: "500.00",
    balance_amount: "500.00",
    status: "issued",
    issued_at: "2026-01-10",
    due_date: "2026-01-31",
  }],
  outstanding_balance: "500.00",
};
export const STUDENT_PORTAL = {
  student: PARENT_PORTAL.children[0].student,
  academic_history: [PARENT_PORTAL.children[0].current_enrolment],
  current_enrolment: PARENT_PORTAL.children[0].current_enrolment,
  subjects: [{
    id: "offering-1",
    subject: SUBJECT,
    is_compulsory: true,
  }],
  timetable: {
    id: "timetable-1",
    version: 1,
    status: "published",
    published_at: "2026-09-01T08:00:00Z",
    slots: [{
      id: "slot-1",
      day_of_week: 1,
      period: 1,
      subject: SUBJECT,
      teacher: "Ada Lovelace",
      room: "R1",
      recurrence: "weekly",
    }],
  },
  attendance: PARENT_CHILD.attendance,
  results: [{
    id: "result-1",
    subject: SUBJECT,
    session: { id: "session-1", name: "2026/2027", code: "2026" },
    term: { id: "term-1", name: "First term", code: "T1" },
    total_score: "86.00",
    grade: "A",
    remark: "Excellent",
    status: "published",
    published_at: "2026-11-01T09:00:00Z",
  }],
  report_cards: [{
    id: "card-1",
    reference: "RC-STU-1",
    version: 1,
    status: "published",
    session: { id: "session-1", name: "2026/2027", code: "2026" },
    term: { id: "term-1", name: "First term", code: "T1" },
    published_at: "2026-11-01T09:00:00Z",
    has_download: true,
  }],
  announcements: [{
    id: "announcement-1",
    title: "Bring textbooks",
    body: "Bring your textbooks tomorrow.",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    published_at: "2026-11-01T09:00:00Z",
  }],
  discussions: [{
    id: "discussion-1",
    title: "Chapter 1 discussion",
    body: "Which method did you use?",
    status: "published",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    published_at: "2026-11-01T10:00:00Z",
    post_count: 1,
  }],
  quizzes: [{
    id: "quiz-1",
    title: "Fractions quiz",
    instructions: "Choose one answer per question.",
    status: "published",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    available_from: "2026-11-01T00:00:00Z",
    available_until: "2026-12-31T23:59:00Z",
    is_open: true,
    published_at: "2026-11-03T09:00:00Z",
    closed_at: null,
    max_score: 2,
    question_count: 1,
    questions: [{
      id: "question-1",
      prompt: "What is 2 + 3?",
      points: 2,
      order: 1,
      choices: [{ id: "choice-1", text: "4", order: 1 }, { id: "choice-2", text: "5", order: 2 }],
    }],
    attempt: null,
  }],
  materials: [{
    id: "material-1",
    title: "Fractions handout",
    description: "Week one",
    material_type: "file",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    content: "",
    external_url: "",
    published_at: "2026-11-01T09:00:00Z",
    has_download: true,
    download_path: "/portal/student/materials/material-1/download/",
  }],
  assignments: [{
    id: "assignment-2",
    title: "Fractions worksheet",
    description: "Complete all questions",
    instructions: "Show your workings.",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    due_at: "2026-12-20T12:00:00Z",
    max_score: 20,
    is_open: true,
    published_at: "2026-11-02T09:00:00Z",
    submission: {
      id: "submission-1",
      status: "graded",
      text_response: "My answers",
      has_file: true,
      filename: "answers.pdf",
      submitted_at: "2026-12-10T10:00:00Z",
      score: "18.00",
      teacher_comment: "Well done.",
      graded_at: "2026-12-11T10:00:00Z",
    },
  }],
};

export const TEACHER_PORTAL = {
  teacher: {
    employee_id: "employee-1",
    employee_number: "EMP-1",
    full_name: "Ada Lovelace",
    email: "ada@example.com",
    institution_id: "inst-1",
    campus: { id: "campus-1", name: "Main campus", code: "main" },
    assignment_count: 1,
    workload_hours: 12,
  },
  assignments: [{
    id: "assignment-1",
    role: "lead",
    status: "active",
    start_date: "2026-09-01",
    end_date: "2027-06-30",
    workload_hours: 12,
    session: { id: "session-1", name: "2026/2027", code: "2026" },
    term: { id: "term-1", name: "First term", code: "T1" },
    class_level: CLASS_LEVEL,
    arm: { id: "arm-1", name: "Gold", code: "G" },
    subject: SUBJECT,
    offering_id: "offering-1",
    student_count: 1,
    published_material_count: 1,
  }],
  students: [{
    id: "student-1",
    admission_number: "STU-1",
    full_name: "Grace Hopper",
    status: "active",
    session: { id: "session-1", name: "2026/2027", code: "2026" },
    class_level: CLASS_LEVEL,
    arm: { id: "arm-1", name: "Gold", code: "G" },
    offering_ids: ["offering-1"],
  }],
  timetable_slots: [{
    id: "slot-1",
    day_of_week: 1,
    period: 1,
    room: "R1",
    recurrence: "weekly",
    teacher: "Ada Lovelace",
    subject: SUBJECT,
    session: { id: "session-1", name: "2026/2027", code: "2026" },
    class_level: CLASS_LEVEL,
    arm: { id: "arm-1", name: "Gold", code: "G" },
    timetable: { id: "timetable-1", name: "Grade 10 timetable", version: 1 },
  }],
  attendance: {
    summary: { present: 1, absent: 0, late: 0, excused: 0, total: 1 },
    recent_sessions: [{
      id: "attendance-1",
      date: "2026-11-20",
      status: "closed",
      subject: SUBJECT,
      session: { id: "session-1", name: "2026/2027", code: "2026" },
      term: { id: "term-1", name: "First term", code: "T1" },
      class_level: CLASS_LEVEL,
      arm: { id: "arm-1", name: "Gold", code: "G" },
      attendance: { present: 1, absent: 0, late: 0, excused: 0, total: 1 },
    }],
    teacher_summary: {
      statuses: { present: 1, absent: 0, late: 0, excused: 0, total: 1 },
      approval: { draft: 0, approved: 1, total: 1 },
    },
    teacher_recent: [{
      id: "teacher-record-1",
      date: "2026-11-20",
      status: "present",
      approval_status: "approved",
    }],
  },
  materials: [{
    id: "material-1",
    title: "Fractions handout",
    description: "Week one",
    material_type: "file",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    content: "",
    external_url: "",
    published_at: "2026-11-01T09:00:00Z",
    has_download: true,
  }],
  announcements: [{
    id: "announcement-1",
    title: "Quiz reminder",
    body: "Review fractions before Friday.",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    published_at: "2026-11-02T09:00:00Z",
  }],
  lms_assignments: [{
    id: "lms-assignment-1",
    title: "Fractions worksheet",
    description: "Complete all questions",
    status: "published",
    due_at: "2026-12-20T12:00:00Z",
    max_score: 20,
    is_open: true,
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    submission_count: 1,
    published_at: "2026-11-02T09:00:00Z",
  }],
  submissions: [{
    id: "submission-1",
    assignment: {
      id: "lms-assignment-1",
      title: "Fractions worksheet",
      max_score: 20,
      due_at: "2026-12-20T12:00:00Z",
      classroom: { id: "classroom-1", title: "Mathematics classroom" },
      subject: SUBJECT,
    },
    student: { id: "student-2", admission_number: "ADM-2", full_name: "Alan Turing" },
    status: "graded",
    text_response: "My answers",
    has_file: true,
    filename: "answers.pdf",
    is_late: false,
    submitted_at: "2026-12-10T10:00:00Z",
    score: "18.00",
    teacher_comment: "Well done.",
    graded_at: "2026-12-11T10:00:00Z",
  }],
  discussions: [{
    id: "discussion-1",
    title: "Chapter 1 discussion",
    body: "Which method did you use?",
    status: "published",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    post_count: 1,
    published_at: "2026-11-01T10:00:00Z",
  }],
  quizzes: [{
    id: "quiz-1",
    title: "Fractions quiz",
    instructions: "Choose one answer per question.",
    status: "published",
    available_from: "2026-11-01T00:00:00Z",
    available_until: "2026-12-31T23:59:00Z",
    is_open: true,
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: SUBJECT,
    question_count: 1,
    attempt_count: 1,
    published_at: "2026-11-03T09:00:00Z",
    closed_at: null,
  }],
  quiz_attempts: [{
    id: "attempt-1",
    quiz: {
      id: "quiz-1",
      title: "Fractions check",
      status: "published",
      is_open: true,
      classroom: { id: "classroom-1", title: "Mathematics classroom" },
      subject: SUBJECT,
    },
    student: { id: "student-3", admission_number: "ADM-3", full_name: "Katherine Johnson" },
    score: 2,
    max_score: 2,
    submitted_at: "2026-11-04T09:00:00Z",
  }],
};

export function baseResponses(user: User | null = ADMIN_USER): FetchResponses {
  const cmsPage = { id: "page-1", slug: "welcome", title: "Welcome", body: "Published school information.", status: "published", is_public: true, featured_media: "media-image", published_at: "2026-11-01T09:00:00Z", seo_title: "Welcome | School", meta_description: "Welcome page", og_title: "Welcome OG", og_description: "Welcome description", og_image_url: "" };
  const draftCmsPage = { id: "page-2", slug: "policies", title: "Policies", body: "School policies.", status: "draft", is_public: true, featured_media: null, published_at: null, seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" };
  const reviewCmsPage = { id: "page-3", slug: "handbook", title: "Handbook", body: "School handbook draft.", status: "review", is_public: true, featured_media: null, published_at: null, scheduled_publish_at: null, seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" };
  const scheduledCmsPage = { id: "page-4", slug: "newsletter", title: "Newsletter", body: "Term newsletter.", status: "scheduled", is_public: true, featured_media: null, published_at: null, scheduled_publish_at: "2026-12-20T10:00:00Z", seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" };
  const cmsPost = { id: "post-1", slug: "term-begins", title: "Term begins", excerpt: "Resumption details", body: "School resumes Monday.", kind: "news", status: "draft", published_at: null, featured_media: null, event_date: null, seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" };
  const publishedCmsPost = { id: "post-2", slug: "founders-day", title: "Founders Day", excerpt: "Celebrate with us", body: "Join the school community.", kind: "event", status: "published", featured_media: "media-image", published_at: "2026-11-02T09:00:00Z", event_date: "2026-12-01", seo_title: "Founders Day | School", meta_description: "Celebrate with us", og_title: "Founders Day OG", og_description: "Celebrate OG", og_image_url: "" };
  const reviewCmsPost = { id: "post-3", slug: "exam-timetable", title: "Exam timetable", excerpt: "Upcoming assessments", body: "Assessment schedule.", kind: "notice", status: "review", featured_media: null, published_at: null, event_date: null, scheduled_publish_at: null, seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" };
  const scheduledCmsPost = { id: "post-4", slug: "open-day", title: "Open day", excerpt: "Visit our school", body: "Open day details.", kind: "notice", status: "scheduled", featured_media: null, published_at: null, scheduled_publish_at: "2026-12-21T10:00:00Z", event_date: null, seo_title: "", meta_description: "", og_title: "", og_description: "", og_image_url: "" };
  const pageHistory = [
    { id: "audit-page-1", action: "cms.page.approved", actor_email: "admin@school.test", change_summary: { from_status: "review", to_status: "published" }, reason: "", created_at: "2026-12-15T12:00:00Z" },
    { id: "audit-page-2", action: "cms.page.submitted_for_review", actor_email: "admin@school.test", change_summary: { from_status: "draft", to_status: "review" }, reason: "", created_at: "2026-12-15T11:00:00Z" },
  ];
  const postHistory = [
    { id: "audit-post-1", action: "cms.post.rejected", actor_email: "admin@school.test", change_summary: { from_status: "review", to_status: "draft" }, reason: "Needs correction", created_at: "2026-12-15T12:30:00Z" },
  ];
  const pageRevisions = [
    { id: "revision-page-2", version: 2, snapshot: { title: "Handbook v2", slug: "handbook", body: "Updated body", status: "published", published_at: "2026-12-15T12:00:00Z", is_public: true }, created_by_email: "admin@school.test", created_at: "2026-12-15T12:00:00Z" },
    { id: "revision-page-1", version: 1, snapshot: { title: "Handbook", slug: "handbook", body: "Original body", status: "draft", published_at: null, is_public: true }, created_by_email: "admin@school.test", created_at: "2026-12-15T11:00:00Z" },
  ];
  const postRevisions = [
    { id: "revision-post-1", version: 1, snapshot: { title: "Exam timetable", slug: "exam-timetable", excerpt: "Upcoming assessments", body: "Assessment schedule.", kind: "notice", status: "review", published_at: null }, created_by_email: "admin@school.test", created_at: "2026-12-15T12:30:00Z" },
  ];
  const cmsMedia = { id: "media-1", title: "School handbook", original_name: "handbook.pdf", content_type: "application/pdf", size: 2048, is_public: false, alt_text: "", created_at: "2026-12-16T10:00:00Z" };
  const cmsPublicImage = { id: "media-image", title: "Campus photo", original_name: "campus.png", content_type: "image/png", size: 4096, is_public: true, alt_text: "School front gate", created_at: "2026-12-17T10:00:00Z" };
  const publicGalleryImage = { id: "media-image", title: "Campus photo", alt_text: "School front gate", content_type: "image/png", src: "/cms/public/media/media-image/content/" };
  const publicFeaturedMedia = { id: "media-image", title: "Campus photo", alt_text: "Featured campus banner", content_type: "image/png", src: "/cms/public/media/media-image/content/" };
  const publicDocument = { id: "media-document", title: "School policies", alt_text: "", content_type: "application/pdf", src: "/cms/public/media/media-document/content/" };
  return {
    "/auth/csrf/": { csrfToken: "test-token" },
    "/auth/me/": user ? { user } : jsonResponse({ detail: "Not authenticated" }, 401),
    "/auth/login/": { user: user || ADMIN_USER },
    "/auth/logout/": {},
    "/health/": { status: "ok", database: "ready" },
    "/academic-sessions/": paginated([SESSION]),
    "/terms/": paginated([TERM]),
    "/class-levels/": paginated([CLASS_LEVEL]),
    "/subjects/": paginated([SUBJECT]),
    "/subject-offerings/": paginated([OFFERING]),
    "/employees/": paginated([EMPLOYEE]),
    "/students/": paginated([STUDENT]),
    "/teacher-assignments/": paginated([{ id: "assignment-1", employee: "employee-1", offering: "offering-1", role: "lead", start_date: "2026-09-01", end_date: "2027-06-30", workload_hours: 12, status: "active" }]),
    "/teacher-assignments/my-assignments/": [{ id: "assignment-1", employee: "employee-1", offering: "offering-1", role: "lead", start_date: "2026-09-01", end_date: "2027-06-30", workload_hours: 12, status: "active" }],
    "/workload-policies/": paginated([{ id: "policy-1", name: "Standard", max_hours: 40, effective_from: "2026-09-01", effective_to: null }]),
    "/timetables/": paginated([{ id: "timetable-1", name: "Grade 10 timetable", session: "session-1", class_level: "class-1", version: 1, status: "draft" }]),
    "/timetable-slots/": paginated([{ id: "slot-1", timetable: "timetable-1", day_of_week: 1, period: 1, offering: "offering-1", employee: "employee-1", room: "R1", recurrence: "weekly", recurrence_interval: 1, recurrence_until: null }]),
    "/attendance-sessions/": paginated([{ id: "attendance-1", attendance_date: "2026-11-20", offering: "offering-1", status: "open" }]),
    "/attendance-records/": paginated([{ id: "record-1", attendance_session: "attendance-1", student: "student-1", status: "present", correction_count: 0 }]),
    "/attendance-sessions/attendance-1/expected-students/": [{ id: "student-1", admission_number: "STU-1", name: "Grace Hopper" }],
    "/teacher-attendance/query/": [{ id: "teacher-record-1", employee: "employee-1", attendance_date: "2026-11-20", status: "present", approval_status: "draft" }],
    "/examinations/results/": paginated([RESULT]),
    "/examinations/assessment-schemes/": paginated([SCHEME]),
    "/examinations/assessment-components/": paginated([COMPONENT]),
    "/examinations/report-cards/": paginated([REPORT_CARD]),
    "/transcripts/requests/": paginated([TRANSCRIPT_REQUEST]),
    "/transcripts/": paginated([TRANSCRIPT]),
    "/cms/pages/": paginated([cmsPage, draftCmsPage, reviewCmsPage, scheduledCmsPage]),
    "POST /cms/pages/page-1/unpublish/": { ...cmsPage, status: "draft", published_at: null },
    "POST /cms/pages/page-1/archive/": { ...cmsPage, status: "archived", published_at: null },
    "POST /cms/pages/page-2/submit_for_review/": { ...draftCmsPage, status: "review" },
    "POST /cms/pages/page-3/approve/": { ...reviewCmsPage, status: "published", published_at: "2026-12-15T12:00:00Z" },
    "POST /cms/pages/page-3/reject/": { ...reviewCmsPage, status: "draft" },
    "POST /cms/pages/page-3/schedule/": { ...reviewCmsPage, status: "scheduled", scheduled_publish_at: "2026-12-20T10:00:00Z" },
    "POST /cms/pages/page-4/cancel_schedule/": { ...scheduledCmsPage, status: "draft", scheduled_publish_at: null },
    "/cms/posts/": paginated([cmsPost, publishedCmsPost, reviewCmsPost, scheduledCmsPost]),
    "POST /cms/posts/post-1/submit_for_review/": { ...cmsPost, status: "review" },
    "POST /cms/posts/post-2/unpublish/": { ...publishedCmsPost, status: "draft", published_at: null },
    "POST /cms/posts/post-2/archive/": { ...publishedCmsPost, status: "archived", published_at: null },
    "POST /cms/posts/post-3/approve/": { ...reviewCmsPost, status: "published", published_at: "2026-12-15T12:30:00Z" },
    "POST /cms/posts/post-3/reject/": { ...reviewCmsPost, status: "draft" },
    "POST /cms/posts/post-3/schedule/": { ...reviewCmsPost, status: "scheduled", scheduled_publish_at: "2026-12-21T10:00:00Z" },
    "POST /cms/posts/post-4/cancel_schedule/": { ...scheduledCmsPost, status: "draft", scheduled_publish_at: null },
    "/cms/pages/page-3/history/": pageHistory,
    "/cms/posts/post-3/history/": postHistory,
    "/cms/pages/page-3/revisions/": pageRevisions,
    "/cms/posts/post-3/revisions/": postRevisions,
    "POST /cms/pages/page-3/revisions/revision-page-1/restore/": { ...reviewCmsPage, title: "Handbook", body: "Original body", status: "draft" },
    "/cms/public/pages/": [{ slug: "welcome", title: "Welcome", body: "Published school information.", published_at: "2026-11-01T09:00:00Z", featured_media: publicFeaturedMedia }],
    "/cms/public/posts/": [{ slug: "term-begins", title: "Term begins", excerpt: "Resumption details", body: "School resumes Monday.", kind: "news", published_at: "2026-11-01T09:00:00Z", event_date: null, featured_media: null }, { slug: "founders-day", title: "Founders Day", excerpt: "Celebrate with us", body: "Join the school community.", kind: "event", published_at: "2026-11-02T09:00:00Z", event_date: "2026-12-01", featured_media: null }, { slug: "sports-day", title: "Sports Day", excerpt: "Annual inter-house meet", body: "Cheer for your house.", kind: "event", published_at: "2026-12-10T09:00:00Z", event_date: "2027-01-15", featured_media: null }, { slug: "pta-meeting", title: "PTA meeting", excerpt: "Parents and teachers", body: "Meeting holds Friday.", kind: "notice", published_at: "2026-11-03T09:00:00Z", event_date: null, featured_media: null }],
    "/cms/menu-items/": paginated([{ id: "menu-1", label: "Home", url: "/", order: 0, is_public: true, is_active: true }]),
    "/cms/public/menu/": [{ label: "Home", url: "/", order: 0 }],
    "/cms/home-sections/": paginated([{ id: "home-1", title: "Welcome", body: "Hello families", link_label: "Learn more", link_url: "/welcome", order: 0, is_public: true, is_active: true }]),
    "/cms/public/home-sections/": [{ title: "Welcome", body: "Hello families", link_label: "Learn more", link_url: "/welcome", order: 0 }],
    "/cms/redirects/": paginated([{ id: "redirect-1", from_path: "/old-home", to_path: "/welcome", is_permanent: true }]),
    "/cms/media/": paginated([cmsMedia, cmsPublicImage]),
    "/cms/public/media/": [publicGalleryImage, publicDocument],
    "/lms/classrooms/": paginated([LMS_CLASSROOM]),
    "/lms/materials/": paginated([LMS_MATERIAL]),
    "/lms/materials/material-1/download/": () =>
      new Response("material file", {
        status: 200,
        headers: { "content-disposition": 'attachment; filename="fractions.pdf"' },
      }),
    "/lms/announcements/": paginated([LMS_ANNOUNCEMENT]),
    "/lms/discussions/": paginated([LMS_DISCUSSION]),
    "/lms/discussions/discussion-1/posts/": [LMS_DISCUSSION_POST],
    "POST /lms/discussions/discussion-1/reply/": {
      ...LMS_DISCUSSION_POST,
      id: "post-2",
      student: null,
      author_name: "Test User",
      body: "Teacher guidance",
    },
    "POST /lms/discussions/discussion-1/posts/post-1/moderate/": (init?: RequestInit) => {
      const body = JSON.parse(String(init?.body ?? "{}")) as { hidden?: boolean };
      return { ...LMS_DISCUSSION_POST, is_hidden: Boolean(body.hidden), hidden_at: body.hidden ? "2026-12-15T10:00:00Z" : null };
    },
    "/lms/quizzes/": paginated([LMS_QUIZ]),
    "/lms/quiz-questions/": paginated([LMS_QUIZ_QUESTION]),
    "/lms/quiz-attempts/": paginated([LMS_QUIZ_ATTEMPT]),
    "/lms/quiz-attempts/attempt-1/": LMS_QUIZ_ATTEMPT,
    "POST /lms/quiz-attempts/attempt-1/review/": (init?: RequestInit) => {
      const body = JSON.parse(String(init?.body ?? "{}")) as { score?: number };
      return { ...LMS_QUIZ_ATTEMPT, score: Number(body.score ?? LMS_QUIZ_ATTEMPT.score) };
    },
    "/lms/assignments/": paginated([LMS_ASSIGNMENT]),
    "/lms/submissions/": paginated([LMS_SUBMISSION]),
    "POST /lms/submissions/submission-1/review/": {
      ...LMS_SUBMISSION,
      status: "graded",
      score: "19.00",
      teacher_comment: "Good work",
      graded_at: "2026-12-11T11:00:00Z",
    },
    "/portal/": TEACHER_PORTAL,
    "/portal/parent/": PARENT_PORTAL,
    "/portal/parent/children/student-1/": PARENT_CHILD,
    "/portal/student/": STUDENT_PORTAL,
  };
}

function apiPath(url: URL): string {
  const configured = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
  const base = new URL(configured, url.origin).pathname.replace(/\/$/, "");
  let pathname = url.pathname;
  if (base && pathname.startsWith(`${base}/`)) pathname = pathname.slice(base.length);
  return `${pathname}${url.search}`;
}

export function installFetch(responses: FetchResponses) {
  const mock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = new URL(String(input), "http://localhost");
    const path = apiPath(url);
    const pathname = url.pathname.replace(/^\/api\/v1/, "");
    const method = (init?.method || "GET").toUpperCase();
    const handler = responses[`${method} ${path}`] ?? responses[path] ?? responses[pathname] ?? responses[`${method} ${pathname}`];
    const value = typeof handler === "function" ? await (handler as (options?: RequestInit) => unknown)(init) : handler;
    if (value instanceof Response) return value;
    if (value === undefined) return new Response(null, { status: 404 });
    if (value === null) return new Response(null, { status: 204 });
    return jsonResponse(value);
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

export function renderApp({ route = "/", user = ADMIN_USER, responses = {} }: { route?: string; user?: User | null; responses?: FetchResponses } = {}) {
  const fetchMock = installFetch({ ...baseResponses(user), ...responses });
  const view = render(
    <MemoryRouter initialEntries={[route]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
  return { ...view, fetchMock };
}
