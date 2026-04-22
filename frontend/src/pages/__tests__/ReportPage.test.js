import { ThemeProvider, createTheme } from "@mui/material/styles";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import ReportPage from "../ReportPage";

const mockNavigate = jest.fn();
const mockLocation = jest.fn();
const mockAutocorrect = jest.fn();
const mockDownloadCorrected = jest.fn();

jest.mock(
 "react-router-dom",
 () => ({
  useLocation: () => mockLocation(),
  useNavigate: () => mockNavigate,
 }),
 { virtual: true },
);

jest.mock("framer-motion", () => ({
 motion: {
  div: ({ children, ...props }) => <div {...props}>{children}</div>,
 },
}));

jest.mock("../../api/client", () => ({
 documentsApi: {
  autocorrect: (...args) => mockAutocorrect(...args),
  downloadCorrected: (...args) => mockDownloadCorrected(...args),
 },
 getApiErrorMessage: (error, fallback) => error?.message || fallback,
}));

describe("ReportPage", () => {
 const theme = createTheme({
  palette: { mode: "dark" },
 });

 const renderPage = () =>
  render(
   <ThemeProvider theme={theme}>
    <ReportPage />
   </ThemeProvider>,
  );

 beforeEach(() => {
  jest.clearAllMocks();
  Storage.prototype.getItem = jest.fn(() => "token-123");
  global.URL.createObjectURL = jest.fn(() => "blob:download");
  global.URL.revokeObjectURL = jest.fn();
 });

 test("starts autocorrect and switches primary action to download", async () => {
  mockLocation.mockReturnValue({
   state: {
    fileName: "report.docx",
    profileId: "bgpu_2023",
    profileName: "GOST",
    reportData: {
     id: "report-1",
     document_id: "doc-1",
     document_name: "report.docx",
     profile_id: "bgpu_2023",
     profile_name: "GOST",
     created_at: "2026-03-06T00:00:00Z",
     document_token: "session-123",
     check_results: {
      total_issues_count: 1,
      issues: [
       {
        type: "font",
        severity: "high",
        description: "Font mismatch",
        location: "Page 1",
        auto_fixable: true,
       },
      ],
     },
    },
   },
  });

  mockAutocorrect.mockResolvedValue({
   success: true,
   corrected_file_path: "report_multipass.docx",
   check_results: {
    total_issues_count: 1,
    issues: [
     {
      type: "spacing",
      severity: "medium",
      description: "Line spacing requires manual review",
      location: "Page 2",
      auto_fixable: false,
     },
    ],
   },
   improvement: {
    before_total_issues: 12,
    after_total_issues: 11,
    resolved_total_issues: 1,
   },
   quality_metrics: {
    autofixable_before: 4,
    autofixable_after: 0,
    autofixable_fixed: 4,
   },
  });

  renderPage();

  const primaryActionButton = screen.getByTestId("report-primary-action");
  fireEvent.click(primaryActionButton);

  await waitFor(() => {
   expect(mockAutocorrect).toHaveBeenCalledWith("session-123", "report.docx", "token-123");
  });

  await waitFor(() => {
   expect(screen.getByTestId("report-primary-action")).toHaveAttribute(
    "aria-label",
    "Скачать исправленный файл",
   );
  });

  // после автокоррекции: числовой ряд "Было / Стало" виден
  expect(screen.getByText("Было")).toBeVisible();
  expect(screen.getByText("Стало")).toBeVisible();

  // текст с autofixable-типами скрыт внутри закрытой раскрывашки
  expect(
    screen.queryByText(/Автоисправляемых типов/),
  ).not.toBeInTheDocument();

  // кнопка раскрывашки присутствует
  expect(screen.getByRole("button", { name: /Подробности исправления/i })).toBeInTheDocument();
 });

 test("downloads corrected file when report already has corrected path", async () => {
  mockLocation.mockReturnValue({
   state: {
    fileName: "report.docx",
    profileId: "bgpu_2023",
    profileName: "GOST",
    reportData: {
     id: "report-2",
     document_id: "doc-2",
     document_name: "report.docx",
     profile_id: "bgpu_2023",
     profile_name: "GOST",
     created_at: "2026-03-06T00:00:00Z",
     corrected_file_path: "report_corrected.docx",
     check_results: {
      total_issues_count: 0,
      issues: [],
     },
    },
   },
  });

  mockDownloadCorrected.mockResolvedValue(new Blob(["docx"]));

  renderPage();

  const primaryActionButton = screen.getByTestId("report-primary-action");
  expect(primaryActionButton).toHaveAttribute("aria-label", "Скачать исправленный файл");

  fireEvent.click(primaryActionButton);

  await waitFor(() => {
   expect(mockDownloadCorrected).toHaveBeenCalledWith("report_corrected.docx", "token-123");
  });
 });

 test("details toggle reveals autofixable summary", async () => {
  mockLocation.mockReturnValue({
   state: {
    fileName: "report.docx",
    profileId: "bgpu_2023",
    profileName: "GOST",
    reportData: {
     document_token: "session-abc",
     check_results: {
      total_issues_count: 2,
      issues: [
       { type: "font", severity: "high", description: "Font mismatch", location: "P1", auto_fixable: true },
       { type: "spacing", severity: "medium", description: "Spacing issue", location: "P2", auto_fixable: true },
      ],
     },
    },
   },
  });

  mockAutocorrect.mockResolvedValue({
   success: true,
   corrected_file_path: "report_corrected.docx",
   check_results: { total_issues_count: 0, issues: [] },
   improvement: { before_total_issues: 2, after_total_issues: 0, resolved_total_issues: 2 },
   quality_metrics: { autofixable_before: 2, autofixable_after: 0, autofixable_fixed: 2 },
  });

  renderPage();
  fireEvent.click(screen.getByTestId("report-primary-action"));

  await waitFor(() =>
   expect(screen.getByRole("button", { name: /Подробности исправления/i })).toBeInTheDocument(),
  );

  // по умолчанию текст скрыт
  expect(screen.queryByText(/Автоисправляемых типов/)).not.toBeInTheDocument();

  // открываем раскрывашку
  fireEvent.click(screen.getByRole("button", { name: /Подробности исправления/i }));

  expect(screen.getByText(/Автоисправляемых типов: было 2, исправлено 2, осталось 0\./)).toBeVisible();
 });

 test("fallback state shows neutral message without alarming color", async () => {
  mockLocation.mockReturnValue({
   state: {
    fileName: "thesis.docx",
    profileId: "bgpu_2023",
    profileName: "GOST",
    reportData: {
     document_token: "session-fallback",
     check_results: {
      total_issues_count: 5,
      issues: [
       { type: "font", severity: "high", description: "Font issue", location: "P1", auto_fixable: true },
      ],
     },
    },
   },
  });

  mockAutocorrect.mockResolvedValue({
   success: false,
   corrected_file_path: "thesis_original.docx",
   check_results: {
    total_issues_count: 5,
    issues: [
     { type: "font", severity: "high", description: "Font issue", location: "P1", auto_fixable: true },
    ],
   },
   improvement: { before_total_issues: 1, after_total_issues: 1 },
   quality_metrics: { fallback_applied: true, autofixable_before: 1, autofixable_after: 0, autofixable_fixed: 0 },
   degradation_detected: true,
  });

  renderPage();
  fireEvent.click(screen.getByTestId("report-primary-action"));

  await waitFor(() =>
   expect(
    screen.getByText(/Автоисправление не применено/),
   ).toBeVisible(),
  );

  // числовой ряд показывает одинаковое число
  const allOnes = screen.getAllByText("1");
  expect(allOnes.length).toBeGreaterThanOrEqual(2);

  // нейтральная пилюля
  expect(screen.getByText(/без изм\./)).toBeVisible();

  // кнопка раскрывашки в fallback-режиме
  expect(screen.getByRole("button", { name: /Почему не получилось/i })).toBeInTheDocument();
 });
});
