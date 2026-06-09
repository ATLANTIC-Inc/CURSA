import { ThemeProvider, createTheme } from "@mui/material/styles";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { CheckHistoryContext } from "../../App";
import { documentsApi } from "../../api/client";
import UploadPage from "../UploadPage";

const mockProfiles = [
 {
  id: "bgpu_2023",
  name: "БГПУ (СТО 7.3-2.5.02-2023)",
  university: "БГПУ",
  description:
   "Стандарт оформления выпускных квалификационных и курсовых работ ФГБОУ ВО БГПУ",
  is_system: true,
 },
];

const mockNavigate = jest.fn();

jest.mock(
 "react-router-dom",
 () => ({
  MemoryRouter: ({ children }) => children,
  useNavigate: () => mockNavigate,
 }),
 { virtual: true },
);

jest.mock("react-hot-toast", () => ({
 __esModule: true,
 default: {
  success: jest.fn(),
  error: jest.fn(),
 },
 toast: {
  success: jest.fn(),
  error: jest.fn(),
 },
 Toaster: () => null,
}));

jest.mock("framer-motion", () => ({
 AnimatePresence: ({ children }) => <>{children}</>,
 motion: {
  div: ({ children, ...props }) => <div {...props}>{children}</div>,
 },
}));

describe("UploadPage", () => {
 const renderUploadPage = async () => {
  const theme = createTheme({
   palette: {
    mode: "dark",
    common: {
     white: "#ffffff",
    },
   },
  });

  const view = render(
   <ThemeProvider theme={theme}>
    <CheckHistoryContext.Provider
     value={{
      history: [],
      addToHistory: jest.fn(),
      removeFromHistory: jest.fn(),
      clearHistory: jest.fn(),
     }}
    >
     <MemoryRouter>
      <UploadPage />
     </MemoryRouter>
    </CheckHistoryContext.Provider>
   </ThemeProvider>,
  );

  await screen.findByText("Профиль проверки");
  return view;
 };

 beforeEach(() => {
  jest.clearAllMocks();
  mockNavigate.mockReset();
  jest.spyOn(documentsApi, "getProfiles").mockResolvedValue(mockProfiles);
  jest.spyOn(documentsApi, "validate").mockResolvedValue({
   score: 0,
   check_results: { total_issues_count: 0 },
  });

  Storage.prototype.getItem = jest.fn((key) => {
   if (key === "cursa_profile") {
    return "bgpu_2023";
   }

   if (key === "cursa_profile_user_selected") {
    return null;
   }

   return null;
  });
  Storage.prototype.setItem = jest.fn();
 });

 afterEach(() => {
  jest.restoreAllMocks();
 });

 test("renders profile selector on upload screen", async () => {
  await renderUploadPage();

  expect(screen.getByText("Профиль проверки")).toBeInTheDocument();
  expect(screen.getByRole("combobox")).toBeInTheDocument();
  expect(screen.getByRole("combobox")).toHaveTextContent(/бгпу/i);
 });

 test("uses BGPU default when user did not explicitly choose a profile", async () => {
  Storage.prototype.getItem = jest.fn((key) => {
   if (key === "cursa_profile") {
    return "unknown_profile";
   }

   if (key === "cursa_profile_user_selected") {
    return null;
   }

   return null;
  });

  await renderUploadPage();

  await waitFor(() => {
   expect(screen.getByRole("combobox")).toHaveTextContent(/бгпу/i);
  });

  expect(Storage.prototype.setItem).toHaveBeenCalledWith("cursa_profile", "bgpu_2023");
 });

 test("stores selected profile from dropdown", async () => {
  await renderUploadPage();

  fireEvent.click(screen.getByRole("combobox"));
  fireEvent.click(screen.getByText(/бгпу/i));

  await waitFor(() => {
   expect(Storage.prototype.setItem).toHaveBeenCalledWith("cursa_profile", "bgpu_2023");
  });
  expect(Storage.prototype.setItem).toHaveBeenCalledWith("cursa_profile_user_selected", "1");
 });

 test("clear selected file button has accessible name", async () => {
  const { container } = await renderUploadPage();

  const fileInput = container.querySelector('input[type="file"]');
  expect(fileInput).toBeInTheDocument();

  const file = new File(["test docx content"], "paper.docx", {
   type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  });

  fireEvent.change(fileInput, { target: { files: [file] } });

  await waitFor(() => {
   expect(
    screen.getByRole("button", {
     name: /очистить выбранный файл/i,
    }),
   ).toBeInTheDocument();
  });
 });
});
