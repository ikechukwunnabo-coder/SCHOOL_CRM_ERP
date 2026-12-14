import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ADMIN_USER, EXAM_OFFICER_USER, REGISTRAR_USER, STUDENT_USER, TEACHER_USER, renderApp } from "./fixtures";

describe("permission-based actions", () => {
  it("shows report card generation to an administrator", async () => {
    renderApp({ route: "/examinations/report-cards", user: ADMIN_USER });
    expect(await screen.findByRole("button", { name: "Generate report card" })).toBeInTheDocument();
  });

  it("hides report card generation from a registrar", async () => {
    renderApp({ route: "/examinations/report-cards", user: REGISTRAR_USER });
    expect(await screen.findByRole("heading", { name: "Report cards" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate report card" })).not.toBeInTheDocument();
  });

  it("shows result approval to an examination officer", async () => {
    renderApp({ route: "/examinations/results", user: EXAM_OFFICER_USER });
    expect(await screen.findByRole("button", { name: "Approve" })).toBeInTheDocument();
  });

  it("hides result approval from a subject teacher", async () => {
    renderApp({ route: "/examinations/results", user: TEACHER_USER });
    expect(await screen.findByRole("heading", { name: "Results workflow" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  });

  it("shows learning material creation to a subject teacher", async () => {
    renderApp({ route: "/lms/materials", user: TEACHER_USER });
    expect(await screen.findByRole("heading", { name: "Learning materials & assignments", level: 2 })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create classroom" })).toBeInTheDocument();
  });

  it("blocks learning materials from a student", async () => {
    renderApp({ route: "/lms/materials", user: STUDENT_USER });
    expect(await screen.findByRole("heading", { name: "Not available" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Learning materials & assignments" })).not.toBeInTheDocument();
  });

  it("blocks the teacher portal from a registrar", async () => {
    renderApp({ route: "/portal/teacher", user: REGISTRAR_USER });
    expect(await screen.findByRole("heading", { name: "Not available" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Teacher portal" })).not.toBeInTheDocument();
  });
});
