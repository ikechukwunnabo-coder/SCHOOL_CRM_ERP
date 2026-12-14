import { Fragment, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { EmptyState, ErrorBanner, LoadingState, PageHeading, StatusBadge } from "../components/Feedback";
import { Panel } from "../components/Panel";

type Guardian = {
  id: string;
  full_name: string;
  first_name: string;
  last_name: string;
  phone: string | null;
  email: string | null;
};

type Student = {
  id: string;
  admission_number: string;
  first_name: string;
  last_name: string;
  full_name: string;
  status: string;
  gender: string;
  date_of_birth: string;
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

type Relationship = {
  relationship: string;
  is_primary: boolean;
  financial_responsibility: boolean;
  authorized_pickup: boolean;
};

type AttendanceSummary = Record<string, number> & { total: number };

type ChildSummary = {
  student: Student;
  relationship: Relationship;
  current_enrolment: Enrolment | null;
  attendance: AttendanceSummary;
  outstanding_balance: string;
};

type ParentPortalPayload = {
  guardian: Guardian | null;
  children: ChildSummary[];
};

type Invoice = {
  id: string;
  invoice_number: string;
  currency: string;
  total_amount: string;
  balance_amount: string;
  status: string;
  issued_at: string | null;
  due_date: string | null;
};

type RecentAttendance = {
  id: string;
  date: string;
  status: string;
  class_level: string;
  arm: string | null;
  subject: string;
};

type ChildDetail = {
  guardian: Guardian;
  student: Student;
  relationship: Relationship;
  current_enrolment: Enrolment | null;
  attendance: { summary: AttendanceSummary; recent: RecentAttendance[] };
  invoices: Invoice[];
  outstanding_balance: string;
};

function classLabel(enrolment: Enrolment | null): string {
  if (!enrolment) return "Not enrolled";
  return [enrolment.class_level.name, enrolment.arm?.name].filter(Boolean).join(" - ");
}

function money(amount: string, currency = ""): string {
  return [currency, amount].filter(Boolean).join(" ");
}

export function ParentPortalPage() {
  const [portal, setPortal] = useState<ParentPortalPayload | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ChildDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<ParentPortalPayload>("/portal/parent/")
      .then((data) => {
        setPortal(data);
        setSelectedId((current) => current || data.children[0]?.student.id || null);
      })
      .catch((cause: Error) => setError(cause.message));
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    setDetail(null);
    setDetailError(null);
    apiFetch<ChildDetail>(`/portal/parent/children/${selectedId}/`)
      .then(setDetail)
      .catch((cause: Error) => setDetailError(cause.message));
  }, [selectedId]);

  if (error) return <ErrorBanner message={error} />;
  if (!portal) return <LoadingState label="Loading parent portal..." />;

  return (
    <div className="page-stack">
      <PageHeading
        title="Parent portal"
        description="Linked children, attendance, enrolment, and fee balances."
      />
      {portal.guardian ? (
        <Panel title={portal.guardian.full_name} description="Guardian account">
          <dl className="result-list">
            <dt>Email</dt>
            <dd>{portal.guardian.email || "-"}</dd>
            <dt>Phone</dt>
            <dd>{portal.guardian.phone || "-"}</dd>
            <dt>Linked children</dt>
            <dd>{portal.children.length}</dd>
          </dl>
        </Panel>
      ) : null}

      <Panel title="Children" description="Select a child to review their portal record.">
        {!portal.children.length ? (
          <EmptyState>No children are linked to this guardian account.</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Admission no.</th>
                  <th>Class</th>
                  <th>Attendance</th>
                  <th>Outstanding</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {portal.children.map((child) => (
                  <tr key={child.student.id}>
                    <td>
                      {child.student.full_name}
                      <div className="muted small">{child.relationship.relationship}</div>
                    </td>
                    <td>{child.student.admission_number}</td>
                    <td>{classLabel(child.current_enrolment)}</td>
                    <td>{child.attendance.total} records</td>
                    <td>{money(child.outstanding_balance)}</td>
                    <td>
                      <button
                        type="button"
                        className="secondary"
                        onClick={() => setSelectedId(child.student.id)}
                        disabled={selectedId === child.student.id}
                      >
                        {selectedId === child.student.id ? "Selected" : "View"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {selectedId ? (
        detailError ? (
          <ErrorBanner message={detailError} />
        ) : !detail ? (
          <LoadingState label="Loading child record..." />
        ) : (
          <>
            <Panel title={`${detail.student.full_name} - ${detail.student.admission_number}`} description="Student profile">
              <dl className="result-list">
                <dt>Status</dt>
                <dd><StatusBadge value={detail.student.status} /></dd>
                <dt>Class</dt>
                <dd>{classLabel(detail.current_enrolment)}</dd>
                <dt>Session</dt>
                <dd>{detail.current_enrolment?.session.name || "-"}</dd>
                <dt>Campus</dt>
                <dd>{detail.student.campus?.name || "-"}</dd>
                <dt>Date of birth</dt>
                <dd>{detail.student.date_of_birth}</dd>
                <dt>Relationship</dt>
                <dd>{detail.relationship.relationship}</dd>
              </dl>
            </Panel>

            <div className="grid">
              <Panel title="Outstanding balance">
                <h3>{money(detail.outstanding_balance)}</h3>
                <p className="muted small">Issued, partially paid, and paid invoices are listed below.</p>
              </Panel>
              <Panel title="Attendance summary">
                <dl className="result-list">
                  {Object.entries(detail.attendance.summary)
                    .filter(([key]) => key !== "total")
                    .map(([key, value]) => (
                      <Fragment key={key}>
                        <dt>{key.replace(/_/g, " ")}</dt>
                        <dd>{value}</dd>
                      </Fragment>
                    ))}
                  <dt>total</dt>
                  <dd>{detail.attendance.summary.total}</dd>
                </dl>
              </Panel>
            </div>

            <Panel title="Invoices">
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Invoice</th>
                      <th>Status</th>
                      <th>Total</th>
                      <th>Balance</th>
                      <th>Issued</th>
                      <th>Due</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.invoices.map((invoice) => (
                      <tr key={invoice.id}>
                        <td>{invoice.invoice_number}</td>
                        <td><StatusBadge value={invoice.status} /></td>
                        <td>{money(invoice.total_amount, invoice.currency)}</td>
                        <td>{money(invoice.balance_amount, invoice.currency)}</td>
                        <td>{invoice.issued_at?.slice(0, 10) || "-"}</td>
                        <td>{invoice.due_date || "-"}</td>
                      </tr>
                    ))}
                    {!detail.invoices.length ? (
                      <tr><td colSpan={6} className="muted">No invoices.</td></tr>
                    ) : null}
                  </tbody>
                </table>
              </div>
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
                    {detail.attendance.recent.map((record) => (
                      <tr key={record.id}>
                        <td>{record.date}</td>
                        <td><StatusBadge value={record.status} /></td>
                        <td>{[record.class_level, record.arm].filter(Boolean).join(" - ")}</td>
                        <td>{record.subject}</td>
                      </tr>
                    ))}
                    {!detail.attendance.recent.length ? (
                      <tr><td colSpan={4} className="muted">No attendance records.</td></tr>
                    ) : null}
                  </tbody>
                </table>
              </div>
            </Panel>
          </>
        )
      ) : null}
    </div>
  );
}
