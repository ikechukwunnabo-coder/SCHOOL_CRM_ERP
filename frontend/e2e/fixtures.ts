import { expect, type Page, type Request as PlaywrightRequest, type Route } from "@playwright/test";

type Row = { id: string } & Record<string, unknown>;
type Call = { method: string; path: string; body: Record<string, unknown> };

export type ApiState = {
  signedIn: boolean;
  calls: Call[];
  sessions: Row[];
  terms: Row[];
  timetables: Row[];
  attendanceSessions: Row[];
  attendanceRecords: Row[];
  teacherAttendance: Row[];
  results: Row[];
  reportCards: Row[];
  transcriptRequests: Row[];
  transcripts: Row[];
};

const USER = {
  id: "user-1",
  email: "admin@school.test",
  first_name: "Test",
  last_name: "Administrator",
  institution: "inst-1",
  campus: "campus-1",
  is_staff: false,
  is_active: true,
  roles: [
    {
      role: "Institution Administrator",
      role_id: "role-admin",
      is_system: true,
      scope_type: "institution",
      scope_ref_id: null,
      institution_id: "inst-1",
    },
    {
      role: "Parent/Guardian",
      role_id: "role-parent",
      is_system: true,
      scope_type: "institution",
      scope_ref_id: null,
      institution_id: "inst-1",
    },
    {
      role: "Student",
      role_id: "role-student",
      is_system: true,
      scope_type: "institution",
      scope_ref_id: null,
      institution_id: "inst-1",
    },
    {
      role: "Subject Teacher",
      role_id: "role-teacher",
      is_system: true,
      scope_type: "institution",
      scope_ref_id: null,
      institution_id: "inst-1",
    },
  ],
};

const PARENT_PORTAL = {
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

const PARENT_CHILD = {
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

const STUDENT_PORTAL = {
  student: PARENT_PORTAL.children[0].student,
  academic_history: [PARENT_PORTAL.children[0].current_enrolment],
  current_enrolment: PARENT_PORTAL.children[0].current_enrolment,
  subjects: [{
    id: "offering-1",
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
      subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
      teacher: "Ada Lovelace",
      room: "R1",
      recurrence: "weekly",
    }],
  },
  attendance: PARENT_CHILD.attendance,
  results: [{
    id: "result-1",
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
    published_at: "2026-11-01T09:00:00Z",
  }],
  discussions: [{
    id: "discussion-1",
    title: "Chapter 1 discussion",
    body: "Which method did you use?",
    status: "published",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
    published_at: "2026-11-01T10:00:00Z",
    post_count: 1,
  }],
  quizzes: [{
    id: "quiz-1",
    title: "Fractions quiz",
    instructions: "Choose one answer per question.",
    status: "published",
    classroom: { id: "classroom-1", title: "Mathematics classroom" },
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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

const TEACHER_PORTAL = {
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
    class_level: { id: "class-1", name: "Grade 10", code: "G10" },
    arm: { id: "arm-1", name: "Gold", code: "G" },
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    class_level: { id: "class-1", name: "Grade 10", code: "G10" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
    session: { id: "session-1", name: "2026/2027", code: "2026" },
    class_level: { id: "class-1", name: "Grade 10", code: "G10" },
    arm: { id: "arm-1", name: "Gold", code: "G" },
    timetable: { id: "timetable-1", name: "Grade 10 timetable", version: 1 },
  }],
  attendance: {
    summary: { present: 1, absent: 0, late: 0, excused: 0, total: 1 },
    recent_sessions: [{
      id: "attendance-1",
      date: "2026-11-20",
      status: "closed",
      subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
      session: { id: "session-1", name: "2026/2027", code: "2026" },
      term: { id: "term-1", name: "First term", code: "T1" },
      class_level: { id: "class-1", name: "Grade 10", code: "G10" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
      subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
    subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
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
      subject: { id: "subject-1", name: "Mathematics", code: "MTH" },
    },
    student: { id: "student-3", admission_number: "ADM-3", full_name: "Katherine Johnson" },
    score: 2,
    max_score: 2,
    submitted_at: "2026-11-04T09:00:00Z",
  }],
};

export function paginated<T>(results: T[]) {
  return { count: results.length, next: null, previous: null, results };
}

function requestBody(request: PlaywrightRequest): Record<string, unknown> {
  const raw = request.postData();
  if (!raw) return {};
  try {
    return JSON.parse(raw) as Record<string, unknown>;
  } catch {
    return {};
  }
}

async function json(route: Route, data: unknown, status = 200) {
  await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(data) });
}

function updateRow(rows: Row[], id: string, changes: Record<string, unknown>) {
  const row = rows.find((item) => item.id === id);
  if (row) Object.assign(row, changes);
}

export async function mockApi(page: Page): Promise<ApiState> {
  const state: ApiState = {
    signedIn: false,
    calls: [],
    sessions: [{ id: "session-1", name: "2026/2027", code: "2026", start_date: "2026-09-01", end_date: "2027-06-30", is_closed: false }],
    terms: [{ id: "term-1", session: "session-1", name: "First term", code: "T1", start_date: "2026-09-01", end_date: "2026-12-18", is_closed: false }],
    timetables: [{ id: "timetable-1", name: "Grade 10 timetable", session: "session-1", class_level: "class-1", version: 1, status: "draft" }],
    attendanceSessions: [{ id: "attendance-1", attendance_date: "2026-11-20", offering: "offering-1", status: "open" }],
    attendanceRecords: [{ id: "record-1", attendance_session: "attendance-1", student: "student-1", status: "present", correction_count: 0 }],
    teacherAttendance: [{ id: "teacher-record-1", employee: "employee-1", attendance_date: "2026-11-20", status: "present", approval_status: "draft" }],
    results: [{
      id: "result-1",
      student: "student-1",
      offering: "offering-1",
      scheme: "scheme-1",
      total_score: "72.00",
      grade: "B",
      status: "submitted",
      component_scores: { CA: "32" },
    }],
    reportCards: [{ id: "card-1", reference: "RC-2026-1", student: "student-1", session: "session-1", term: "term-1", version: 1, status: "published", published_at: "2026-11-01" }],
    transcriptRequests: [{ id: "request-1", student: "student-1", purpose: "University application", requested_kind: "official", status: "approved", decision_reason: "" }],
    transcripts: [{ id: "transcript-1", reference_number: "TR-2026-1", student: "student-1", version: 1, kind: "official", status: "generated", issued_to: "" }],
  };

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/api\/v1/, "") || "/";
    const method = request.method();
    const body = requestBody(request);
    state.calls.push({ method, path, body });

    if (method === "GET" && path === "/auth/csrf/") return json(route, { csrfToken: "e2e-token" });
    if (method === "GET" && path === "/auth/me/") {
      return state.signedIn ? json(route, { user: USER }) : json(route, { detail: "Not authenticated" }, 401);
    }
    if (method === "POST" && path === "/auth/login/") {
      state.signedIn = true;
      return json(route, { user: USER });
    }
    if (method === "POST" && path === "/auth/logout/") {
      state.signedIn = false;
      return json(route, {});
    }
    if (method === "GET" && path === "/health/") return json(route, { status: "ok", database: "ready" });

    if (method === "GET" && /^\/attendance-sessions\/[^/]+\/expected-students\/$/.test(path)) {
      return json(route, [{ id: "student-1", admission_number: "STU-1", name: "Grace Hopper" }]);
    }
    if (method === "GET" && /^\/examinations\/report-cards\/[^/]+\/download\/$/.test(path)) {
      await route.fulfill({
        status: 200,
        contentType: "application/pdf",
        headers: { "content-disposition": 'attachment; filename="RC-2026-1.pdf"' },
        body: "%PDF-1.4 report card",
      });
      return;
    }
    if (method === "GET" && /^\/portal\/student\/report-cards\/[^/]+\/download\/$/.test(path)) {
      await route.fulfill({
        status: 200,
        contentType: "application/pdf",
        headers: { "content-disposition": 'attachment; filename="RC-STU-1.pdf"' },
        body: "%PDF-1.4 student report card",
      });
      return;
    }
    if (method === "GET" && /^\/transcripts\/[^/]+\/download\/$/.test(path)) {
      await route.fulfill({
        status: 200,
        contentType: "application/pdf",
        headers: { "content-disposition": 'attachment; filename="TR-2026-1.pdf"' },
        body: "%PDF-1.4 transcript",
      });
      return;
    }

    if (method === "GET" && path === "/cms/public/pages/") {
      return json(route, [{ slug: "welcome", title: "Welcome", body: "Published school information." }]);
    }
    if (method === "GET" && path === "/cms/public/posts/") {
      return json(route, [{ slug: "term-begins", title: "Term begins", excerpt: "Resumption details", body: "School resumes Monday.", kind: "news", published_at: "2026-11-01T09:00:00Z", event_date: null }]);
    }
    if (method === "GET" && path === "/cms/public/menu/") {
      return json(route, [{ label: "Home", url: "/", order: 1 }]);
    }
    if (method === "GET" && path === "/finance/dashboard/") {
      return json(route, { invoices: { count: 1 }, payments: { count: 2 } });
    }
    if (method === "GET" && path === "/accounting/dashboard/") {
      return json(route, { journal_entries: { count: 1 }, accounts: { count: 3 } });
    }
    if (method === "GET" && path === "/notifications/dashboard/") {
      return json(route, { notifications: { count: 4 }, templates: { count: 2 } });
    }
    if (method === "GET" && path === "/finance/reconciliation-records/summary/") {
      return json(route, { count: 1, unresolved_count: 1, by_status: { pending: 1 } });
    }
    if (method === "GET" && path === "/portal/") {
      return json(route, TEACHER_PORTAL);
    }
    if (method === "GET" && path === "/portal/parent/") {
      return json(route, PARENT_PORTAL);
    }
    if (method === "GET" && path === "/portal/parent/children/student-1/") {
      return json(route, PARENT_CHILD);
    }
    if (method === "GET" && path === "/portal/student/") {
      return json(route, STUDENT_PORTAL);
    }

    if (method === "GET" && path === "/lms/discussions/discussion-1/posts/") {
      return json(route, [{
        id: "post-1",
        thread: "discussion-1",
        author_name: "Alan Turing",
        student: { id: "student-2", admission_number: "ADM-2", full_name: "Alan Turing" },
        body: "I used equivalent fractions.",
        created_at: "2026-11-01T11:00:00Z",
        updated_at: "2026-11-01T11:00:00Z",
      }]);
    }

    const lists: Record<string, Row[]> = {
      "/academic-sessions/": state.sessions,
      "/terms/": state.terms,
      "/class-levels/": [{ id: "class-1", name: "Grade 10", code: "G10" }],
      "/subjects/": [{ id: "subject-1", name: "Mathematics", code: "MTH" }],
      "/subject-offerings/": [{ id: "offering-1", session: "session-1", term: "term-1", class_level: "class-1", subject: "subject-1" }],
      "/employees/": [{ id: "employee-1", employee_number: "EMP-1", first_name: "Ada", last_name: "Lovelace" }],
      "/students/": [{ id: "student-1", admission_number: "STU-1", first_name: "Grace", last_name: "Hopper" }],
      "/teacher-assignments/": [{ id: "assignment-1", employee: "employee-1", offering: "offering-1", role: "lead", start_date: "2026-09-01", end_date: "2027-06-30", workload_hours: 12, status: "active" }],
      "/teacher-assignments/my-assignments/": [{ id: "assignment-1", employee: "employee-1", offering: "offering-1", role: "lead", start_date: "2026-09-01", end_date: "2027-06-30", workload_hours: 12, status: "active" }],
      "/workload-policies/": [{ id: "policy-1", name: "Standard", max_hours: 40, effective_from: "2026-09-01", effective_to: null }],
      "/timetables/": state.timetables,
      "/timetable-slots/": [{ id: "slot-1", timetable: "timetable-1", day_of_week: 1, period: 1, offering: "offering-1", employee: "employee-1", room: "R1", recurrence: "weekly", recurrence_interval: 1, recurrence_until: null }],
      "/attendance-sessions/": state.attendanceSessions,
      "/attendance-records/": state.attendanceRecords,
      "/teacher-attendance/query/": state.teacherAttendance,
      "/examinations/results/": state.results,
      "/examinations/assessment-schemes/": [{ id: "scheme-1", name: "Grade 10 scheme", code: "G10-2026" }],
      "/examinations/assessment-components/": [{ id: "component-1", scheme: "scheme-1", code: "CA", name: "Continuous assessment", max_marks: "40", weight: "40" }],
      "/examinations/report-cards/": state.reportCards,
      "/transcripts/requests/": state.transcriptRequests,
      "/transcripts/": state.transcripts,
      "/lms/classrooms/": [{ id: "classroom-1", offering: "offering-1", offering_label: "Mathematics - Grade 10", title: "Mathematics classroom", description: "Class resources", status: "published", published_at: "2026-11-01T09:00:00Z" }],
      "/lms/materials/": [{ id: "material-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: { id: "subject-1", name: "Mathematics", code: "MTH" }, title: "Fractions handout", description: "Week one", material_type: "file", filename: "fractions.pdf", has_file: true, external_url: "", content: "", status: "published", published_at: "2026-11-01T09:00:00Z" }],
      "/lms/announcements/": [{ id: "announcement-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: { id: "subject-1", name: "Mathematics", code: "MTH" }, title: "Bring textbooks", body: "Bring your textbooks tomorrow.", status: "published", published_at: "2026-11-01T09:00:00Z" }],
      "/lms/discussions/": [{ id: "discussion-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: { id: "subject-1", name: "Mathematics", code: "MTH" }, title: "Chapter 1 discussion", body: "Which method did you use?", status: "published", published_at: "2026-11-01T10:00:00Z", post_count: 1 }],
      "/lms/quizzes/": [{ id: "quiz-1", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: { id: "subject-1", name: "Mathematics", code: "MTH" }, title: "Fractions quiz", instructions: "Choose one answer per question.", status: "published", available_from: null, available_until: null, published_at: "2026-11-03T09:00:00Z", closed_at: null, question_count: 1, attempt_count: 1, max_score: 2 }],
      "/lms/quiz-questions/": [{ id: "question-1", quiz: "quiz-1", quiz_title: "Fractions quiz", campus: null, prompt: "What is 2 + 3?", points: 2, order: 1, choices: [{ id: "choice-1", question: "question-1", text: "4", is_correct: false, order: 1 }, { id: "choice-2", question: "question-1", text: "5", is_correct: true, order: 2 }] }],
      "/lms/quiz-attempts/": [{ id: "attempt-1", quiz: "quiz-1", quiz_title: "Fractions quiz", student: { id: "student-1", admission_number: "STU-1", full_name: "Grace Hopper" }, score: 2, max_score: 2, submitted_at: "2026-11-04T09:00:00Z", answers: [{ question: "question-1", question_prompt: "What is 2 + 3?", selected_choice: "choice-2", selected_choice_text: "5", is_correct: true, points_awarded: 2 }] }],
      "/lms/assignments/": [{ id: "assignment-2", classroom: "classroom-1", classroom_title: "Mathematics classroom", subject: { id: "subject-1", name: "Mathematics", code: "MTH" }, title: "Fractions worksheet", description: "Complete all questions", instructions: "Show your workings.", due_at: "2026-12-20T12:00:00Z", max_score: 20, status: "published", is_open: true, published_at: "2026-11-02T09:00:00Z", submission_count: 1, graded_count: 1 }],
      "/lms/submissions/": [{ id: "submission-1", assignment: "assignment-2", assignment_title: "Fractions worksheet", student: { id: "student-1", admission_number: "STU-1", full_name: "Grace Hopper" }, status: "graded", text_response: "My answers", has_file: true, filename: "answers.pdf", is_late: false, submitted_at: "2026-12-10T10:00:00Z", score: "18.00", teacher_comment: "Well done.", graded_by_name: "Ada Lovelace", graded_at: "2026-12-11T10:00:00Z" }],
      "/finance/reconciliation-records/": [{ id: "recon-1", provider: "mock", reference: "PAY-1", amount: "100.00", currency: "NGN", status: "pending" }],
      "/audit/logs/": [{ id: "audit-1", created_at: "2026-11-27T10:00:00Z", actor_email: "admin@school.test", action: "finance.export", target_type: "Invoice", target_id: "invoice-1", reason: "" }],
      "/cms/pages/": [{ id: "page-1", slug: "welcome", title: "Welcome", body: "Published school information.", status: "published", is_public: true, scheduled_publish_at: null }, { id: "page-2", slug: "handbook", title: "Handbook", body: "School handbook draft.", status: "review", is_public: true, scheduled_publish_at: null }, { id: "page-3", slug: "newsletter", title: "Newsletter", body: "Term newsletter.", status: "scheduled", is_public: true, scheduled_publish_at: "2026-12-20T10:00:00Z" }],
      "/cms/posts/": [{ id: "post-1", slug: "term-begins", title: "Term begins", excerpt: "Resumption details", body: "School resumes Monday.", kind: "news", status: "draft", published_at: null, scheduled_publish_at: null }, { id: "post-2", slug: "exam-timetable", title: "Exam timetable", excerpt: "Upcoming assessments", body: "Assessment schedule.", kind: "notice", status: "review", published_at: null, scheduled_publish_at: null }, { id: "post-3", slug: "open-day", title: "Open day", excerpt: "Visit our school", body: "Open day details.", kind: "notice", status: "scheduled", published_at: null, scheduled_publish_at: "2026-12-21T10:00:00Z", event_date: null }],
      "/cms/menu-items/": [{ id: "menu-1", label: "Home", url: "/", order: 1, is_public: true, is_active: true }],
      "/cms/redirects/": [{ id: "redirect-1", from_path: "/old-home", to_path: "/welcome", is_permanent: true }],
    };
    if (method === "GET") {
      const historyMatch = path.match(/^\/cms\/(pages|posts)\/([^/]+)\/history\/$/);
      if (historyMatch) {
        const kind = historyMatch[1] === "pages" ? "page" : "post";
        return json(route, [{ id: `audit-${kind}-1`, action: `cms.${kind}.approved`, actor_email: "admin@school.test", change_summary: { from_status: "review", to_status: "published" }, reason: "", created_at: "2026-12-15T12:00:00Z" }]);
      }
    }
    if (method === "GET" && lists[path]) return json(route, paginated(lists[path]));

    if (method === "POST" && path === "/academic-sessions/") {
      const row: Row = { id: `session-${state.sessions.length + 1}`, ...body, is_closed: false };
      state.sessions.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/terms/") {
      const row: Row = { id: `term-${state.terms.length + 1}`, ...body, is_closed: false };
      state.terms.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/timetables/") {
      const row: Row = { id: `timetable-${state.timetables.length + 1}`, ...body, version: 1, status: "draft" };
      state.timetables.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/attendance-sessions/open/") {
      const row: Row = { id: `attendance-${state.attendanceSessions.length + 1}`, ...body, status: "open" };
      state.attendanceSessions.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/workload-policies/") {
      return json(route, { id: `policy-${state.calls.length}`, ...body }, 201);
    }
    if (method === "POST" && path === "/teacher-attendance/mark/") {
      const row: Row = { id: `teacher-record-${state.teacherAttendance.length + 1}`, ...body, approval_status: "draft" };
      state.teacherAttendance.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/examinations/results/") {
      const row: Row = { id: `result-${state.results.length + 1}`, ...body, total_score: "0.00", grade: "-", status: "draft" };
      state.results.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/examinations/results/submit/") return json(route, { submitted: 1 });
    if (method === "POST" && path === "/examinations/report-cards/generate/") {
      const row: Row = {
        id: `card-${state.reportCards.length + 1}`,
        reference: `RC-2026-${state.reportCards.length + 1}`,
        student: String(body.student),
        session: String(body.session),
        term: body.term || null,
        version: 1,
        status: "published",
        published_at: "2026-11-23",
      };
      state.reportCards.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/transcripts/requests/") {
      const row: Row = { id: `request-${state.transcriptRequests.length + 1}`, ...body, status: "submitted", decision_reason: "" };
      state.transcriptRequests.push(row);
      return json(route, row, 201);
    }
    if (method === "POST" && path === "/transcripts/verify/") {
      return json(route, {
        valid: true,
        status: "valid",
        checked_at: "2026-11-23T12:00:00Z",
        institution: { name: "Example School", code: "EX" },
        reference_number: "TR-2026-1",
        version: 1,
        kind: "official",
      });
    }

    let match = path.match(/^\/academic-sessions\/([^/]+)\/close\/$/);
    if (method === "POST" && match) {
      updateRow(state.sessions, match[1], { is_closed: true });
      return json(route, { id: match[1], is_closed: true });
    }
    match = path.match(/^\/cms\/(pages|posts)\/([^/]+)\/(submit_for_review|approve|reject|publish|unpublish|archive|schedule|cancel_schedule)\/$/);
    if (method === "POST" && match) {
      const [, , id, action] = match;
      const status = action === "approve" || action === "publish" ? "published" : action === "schedule" ? "scheduled" : action === "reject" || action === "unpublish" || action === "cancel_schedule" ? "draft" : action === "archive" ? "archived" : "review";
      const scheduledPublishAt = action === "schedule" ? String(body.scheduled_publish_at) : null;
      return json(route, { id, status, published_at: status === "published" ? "2026-12-15T12:00:00Z" : null, scheduled_publish_at: scheduledPublishAt });
    }
    match = path.match(/^\/timetables\/([^/]+)\/(add-slot|approve|publish|revise)\/$/);
    if (method === "POST" && match) {
      const [, id, action] = match;
      const changes = action === "approve" ? { approved_at: "2026-11-23T12:00:00Z" } : action === "publish" ? { status: "published" } : action === "revise" ? { status: "draft", version: 2 } : {};
      updateRow(state.timetables, id, changes);
      return json(route, { id, action, ...changes });
    }
    match = path.match(/^\/teacher-assignments\/([^/]+)\/reassign\/$/);
    if (method === "POST" && match) return json(route, { id: match[1], ...body });
    match = path.match(/^\/attendance-sessions\/([^/]+)\/mark\/$/);
    if (method === "POST" && match) {
      const row: Row = { id: `record-${state.attendanceRecords.length + 1}`, attendance_session: match[1], ...body, correction_count: 0 };
      state.attendanceRecords.push(row);
      return json(route, row, 201);
    }
    match = path.match(/^\/attendance-sessions\/([^/]+)\/close\/$/);
    if (method === "POST" && match) {
      updateRow(state.attendanceSessions, match[1], { status: "closed" });
      return json(route, { id: match[1], status: "closed" });
    }
    match = path.match(/^\/attendance-records\/([^/]+)\/correct\/$/);
    if (method === "POST" && match) {
      updateRow(state.attendanceRecords, match[1], { status: body.new_status, correction_count: 1 });
      return json(route, { id: match[1], ...body });
    }
    match = path.match(/^\/teacher-attendance\/([^/]+)\/approve\/$/);
    if (method === "POST" && match) {
      updateRow(state.teacherAttendance, match[1], { approval_status: "approved" });
      return json(route, { id: match[1], approval_status: "approved" });
    }
    match = path.match(/^\/examinations\/results\/([^/]+)\/(approve|publish|return-for-correction|correct)\/$/);
    if (method === "POST" && match) {
      const [, id, action] = match;
      const status = action === "approve" ? "approved" : action === "publish" ? "published" : "submitted";
      updateRow(state.results, id, { status, ...(action === "correct" ? { component_scores: body.component_scores } : {}) });
      return json(route, { id, status });
    }
    match = path.match(/^\/transcripts\/requests\/([^/]+)\/(review|approve|reject|generate)\/$/);
    if (method === "POST" && match) {
      const [, id, action] = match;
      const status = action === "generate" ? "generated" : `${action}ed`;
      updateRow(state.transcriptRequests, id, { status, decision_reason: String(body.reason || "") });
      return json(route, { id, verification_token: action === "generate" ? "verify-token-123" : undefined });
    }
    match = path.match(/^\/transcripts\/([^/]+)\/(issue|correct|revoke)\/$/);
    if (method === "POST" && match) {
      const [, id, action] = match;
      const status = action === "issue" ? "issued" : action === "correct" ? "corrected" : "revoked";
      updateRow(state.transcripts, id, { status, ...(action === "issue" ? { issued_to: String(body.issued_to || "") } : {}) });
      return json(route, { id, verification_token: action === "correct" ? "verify-token-123" : undefined });
    }
    if (method === "POST" && path === "/lms/announcements/") {
      return json(route, { id: `announcement-${state.calls.length}`, ...body, status: "draft" }, 201);
    }
    match = path.match(/^\/lms\/announcements\/([^/]+)\/publish\/$/);
    if (method === "POST" && match) {
      return json(route, { id: match[1], status: "published" });
    }
    if (method === "POST" && path === "/lms/quizzes/") {
      return json(route, { id: `quiz-${state.calls.length}`, ...body, status: "draft", question_count: 0, attempt_count: 0, max_score: 0 }, 201);
    }
    if (method === "POST" && path === "/lms/quiz-questions/") {
      return json(route, { id: `question-${state.calls.length}`, ...body, quiz_title: "Fractions quiz" }, 201);
    }
    match = path.match(/^\/lms\/quizzes\/([^/]+)\/(publish|close)\/$/);
    if (method === "POST" && match) {
      return json(route, { id: match[1], status: match[2] === "publish" ? "published" : "closed" });
    }
    match = path.match(/^\/portal\/student\/quizzes\/([^/]+)\/submit\/$/);
    if (method === "POST" && match) {
      return json(route, { id: "attempt-2", quiz: match[1], score: 2, max_score: 2, submitted_at: "2026-12-13T10:00:00Z", answers: [] }, 201);
    }
    if (method === "POST" && path === "/lms/discussions/") {
      return json(route, { id: `discussion-${state.calls.length}`, ...body, status: "draft", post_count: 0 }, 201);
    }
    match = path.match(/^\/lms\/discussions\/([^/]+)\/publish\/$/);
    if (method === "POST" && match) {
      return json(route, { id: match[1], status: "published" });
    }
    match = path.match(/^\/lms\/discussions\/([^/]+)\/lock\/$/);
    if (method === "POST" && match) {
      return json(route, { id: match[1], status: "locked" });
    }
    match = path.match(/^\/portal\/student\/discussions\/([^/]+)\/posts\/$/);
    if (method === "GET" && match) {
      return json(route, [{
        id: "post-1",
        body: "I used the fraction method.",
        author_name: "Grace Hopper",
        student: { id: "student-1", admission_number: "STU-1", full_name: "Grace Hopper" },
        created_at: "2026-11-02T09:00:00Z",
      }]);
    }
    match = path.match(/^\/portal\/student\/discussions\/([^/]+)\/reply\/$/);
    if (method === "POST" && match) {
      return json(route, {
        id: "post-2",
        body: body.body || "",
        author_name: "Grace Hopper",
        student: { id: "student-1", admission_number: "STU-1", full_name: "Grace Hopper" },
        created_at: "2026-11-03T09:00:00Z",
      }, 201);
    }
    if (method === "POST" && path === "/lms/assignments/") {
      return json(route, { id: `assignment-${state.calls.length}`, ...body, status: "draft", submission_count: 0, graded_count: 0, is_open: false }, 201);
    }
    match = path.match(/^\/lms\/assignments\/([^/]+)\/publish\/$/);
    if (method === "POST" && match) {
      return json(route, { id: match[1], status: "published", is_open: true });
    }
    match = path.match(/^\/lms\/submissions\/([^/]+)\/review\/$/);
    if (method === "POST" && match) {
      return json(route, { id: match[1], ...body, graded_by_name: "Admin User", graded_at: "2026-12-11T10:00:00Z" });
    }
    match = path.match(/^\/portal\/student\/assignments\/([^/]+)\/submit\/$/);
    if (method === "POST" && match) {
      return json(route, { id: "submission-2", assignment: match[1], status: body.status || "submitted", text_response: body.text_response || "", has_file: false, filename: "", submitted_at: "2026-12-12T10:00:00Z", score: null, teacher_comment: "", graded_at: null }, 201);
    }

    return json(route, { detail: `Unhandled ${method} ${path}` }, 404);
  });
  return state;
}

export function panel(page: Page, title: string) {
  return page.locator("section").filter({ has: page.getByRole("heading", { name: title, exact: true }) });
}

export async function goToWorkflow(page: Page, label: string) {
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: label, exact: true }).click();
}

export async function login(page: Page): Promise<ApiState> {
  const state = await mockApi(page);
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "School CRM & ERP", level: 1 })).toBeVisible();
  await page.getByLabel("Email").fill("admin@school.test");
  await page.getByLabel("Password").fill("Passw0rd!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "School operations", level: 2 })).toBeVisible();
  return state;
}
