import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import MultilingualDocumentReader from "./MultilingualDocumentReader";
import DocumentReaderPage from "../pages/DocumentReaderPage";

jest.mock("../hooks/useAuth", () => ({ useAuth: () => ({ user: { role: "LAWYER" } }) }));
jest.mock("react-router-dom", () => ({
  useParams: () => ({ id: "7" }),
  useLocation: () => ({ state: null }),
  useSearchParams: () => [new URLSearchParams()],
}), { virtual: true });
import { getReaderDocument, downloadOriginalDocument } from "../services/documentReaderService";
import { translateResultText } from "../services/researchService";
import { documentParagraphs, translatedPrintHtml } from "../utils/documentReader";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key) => key }) }));
jest.mock("../context/LanguageContext", () => ({ useLanguage: () => ({ language: "ta" }) }));
jest.mock("../services/documentReaderService", () => ({
  getReaderDocument: jest.fn(),
  downloadOriginalDocument: jest.fn(),
}));
jest.mock("../services/researchService", () => ({
  queueTextTranslation: (run) => Promise.resolve().then(run),
  translateResultText: jest.fn(),
}));

const source = {
  id: 7, title: "Anita Devi v. Test", citation: "2024 INSC 12",
  text: "1. The court heard both parties.\f2. The court read the filing.",
  has_pdf: true, text_kind: "document", protected_terms: ["2024 INSC 12"],
};

beforeEach(() => {
  jest.resetAllMocks();
  getReaderDocument.mockResolvedValue(source);
});

test("lawyer excerpt uses text attribution even on direct navigation", async () => {
  getReaderDocument.mockResolvedValue({ ...source, provider: "indian_kanoon", text_kind: "excerpt" });
  render(<DocumentReaderPage />);
  expect(await screen.findByText("Powered by Indian Kanoon")).toBeTruthy();
  expect(screen.queryByAltText("Powered by Indian Kanoon")).toBeNull();
});

test("text attribution replaces the default reader logo", async () => {
  getReaderDocument.mockResolvedValue({ ...source, provider: "indian_kanoon" });
  const { rerender } = render(<MultilingualDocumentReader id={7} textAttribution />);
  expect(await screen.findByText("Powered by Indian Kanoon")).toBeTruthy();
  expect(screen.queryByAltText("Powered by Indian Kanoon")).toBeNull();
  rerender(<MultilingualDocumentReader id={7} />);
  expect(screen.getByAltText("Powered by Indian Kanoon")).toBeTruthy();
});

test("StrictMode starts the embedded reader and reselecting the site language keeps the job alive", async () => {
  const title = "Section 19 in Test Act";
  getReaderDocument.mockResolvedValue({ ...source, title, text: title + "\n\n19. Residence orders",
    protected_terms: [title, "2024 INSC 12"] });
  let finish;
  translateResultText.mockImplementationOnce(() => new Promise((resolve) => {
    finish = () => resolve(["சோதனைச் சட்டம்"]);
  })).mockResolvedValueOnce(["குடியிருப்பு ஆணைகள்"]);
  render(<StrictMode><MultilingualDocumentReader id={7} preferTranslated /></StrictMode>);
  await waitFor(() => expect(finish).toBeDefined());
  expect(translateResultText).toHaveBeenCalledWith([title], "ta", ["2024 INSC 12"]);
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "ta" } });
  await act(async () => finish());
  await screen.findByText("19. குடியிருப்பு ஆணைகள்");
  expect(screen.getByText("சோதனைச் சட்டம்")).toBeTruthy();
  expect(screen.getByRole("progressbar").value).toBe(2);
  expect(screen.getByRole("button", { name: "documentReader.savePdf" }).disabled).toBe(false);
  expect(translateResultText).toHaveBeenCalledTimes(2);
});

test("reads originals first, translates on demand, and keeps original PDF access", async () => {
  translateResultText.mockResolvedValueOnce(["நீதிமன்றம் இரு தரப்பினரையும் கேட்டது.", "நீதிமன்றம் ஆவணத்தைப் படித்தது."]);
  render(<MultilingualDocumentReader id={7} standalone />);
  await screen.findByText("1. The court heard both parties.");
  expect(translateResultText).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "documentReader.downloadOriginal" }));
  expect(downloadOriginalDocument).toHaveBeenCalledWith(7, source.title);
  fireEvent.click(screen.getByRole("button", { name: "documentReader.sideBySide" }));
  expect(screen.getByRole("button", { name: "documentReader.savePdf" }).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translateVisible" }));
  await screen.findByText("2. நீதிமன்றம் ஆவணத்தைப் படித்தது.");
  expect(screen.getByText("1. The court heard both parties.")).toBeTruthy();
  expect(screen.getAllByText("documentReader.sourcePage")).toHaveLength(2);
  expect(screen.getByRole("button", { name: "documentReader.savePdf" }).disabled).toBe(false);
  expect(translateResultText).toHaveBeenCalledWith(["The court heard both parties.", "The court read the filing."], "ta", ["2024 INSC 12"]);
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translated" }));
  expect(screen.queryByText("1. The court heard both parties.")).toBeNull();
});

test("discards an in-flight reply for the previous language", async () => {
  let resolve;
  translateResultText.mockImplementationOnce(() => new Promise((done) => { resolve = done; }));
  translateResultText.mockResolvedValue(["अदालत ने पक्षों को सुना।", "अदालत ने पक्षों को सुना।"]);
  render(<MultilingualDocumentReader id={7} />);
  await screen.findByText("1. The court heard both parties.");
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translated" }));
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translateAll" }));
  await waitFor(() => expect(resolve).toBeDefined());
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "hi" } });
  await act(async () => resolve(["பழைய பதில்"]));
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translateAll" }));
  await screen.findByText("2. अदालत ने पक्षों को सुना।");
  expect(screen.queryByText("1. பழைய பதில்")).toBeNull();
});

test("preserves completed segments and resumes after a translation failure", async () => {
  getReaderDocument.mockResolvedValue({
    ...source, text: "1. First paragraph.\n\n2. Second paragraph.\n\n3. Third paragraph.\n\n4. Last paragraph.",
  });
  translateResultText.mockResolvedValueOnce(["முதலாம் பதில்", "இரண்டாம் பதில்", "மூன்றாம் பதில்"])
    .mockRejectedValueOnce(new Error("unavailable")).mockResolvedValueOnce(["கடைசிப் பதில்"]);
  render(<MultilingualDocumentReader id={7} />);
  await screen.findByText("1. First paragraph.");
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translated" }));
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translateAll" }));
  await screen.findByText("documentReader.translationFailed");
  expect(screen.getByText("1. முதலாம் பதில்")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "documentReader.translateAll" }));
  await screen.findByText("4. கடைசிப் பதில்");
  expect(translateResultText).toHaveBeenCalledTimes(3);
  expect(translateResultText).toHaveBeenLastCalledWith(["Last paragraph."], "ta", ["2024 INSC 12"]);
});

test("keeps references intact at chunk boundaries and escapes printable metadata", () => {
  const reference = "Section 12(3)(a)";
  const content = "word ".repeat(59) + reference + " continues.";
  const rows = documentParagraphs("1. " + content, [reference]);
  expect(rows[0].marker).toBe("1. ");
  expect(rows[0].parts.map(({ value }) => value).join("")).toBe(content);
  expect(rows[0].parts.some(({ value }) => value.includes(reference))).toBe(true);
  const html = translatedPrintHtml({
    source: { title: "<script>alert(1)</script>", citation: "2024 INSC 12" },
    language: "ta", notice: "Unofficial machine translation", rows,
    translations: {}, pageLabel: String,
  });
  expect(html).toContain("Nirmala UI");
  expect(html).toContain("2024 INSC 12");
  expect(html).toContain("Unofficial machine translation");
  expect(html).not.toContain("<script>");
});
