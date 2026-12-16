import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import CitizenLegalResearchPage from "./CitizenLegalResearchPage";
import { searchResearchCases, translateResultText } from "../../services/researchService";
import { transliterateText } from "../../services/transliterationService";

let mockLanguage = "en";
const mockNavigate = jest.fn();
jest.mock("react-router-dom", () => ({ useNavigate: () => mockNavigate }), { virtual: true });
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key) => key }) }));
jest.mock("../../context/LanguageContext", () => ({ useLanguage: () => ({ language: mockLanguage }) }));
jest.mock("../../services/transliterationService", () => ({ transliterateText: jest.fn() }));
jest.mock("../../services/researchService", () => ({
  searchResearchCases: jest.fn(),
  queueTextTranslation: (run) => Promise.resolve().then(run),
  translateResultText: jest.fn(),
}));

const first = {
  id: 7, doc_id: "local-7", title: "Article 21 in Constitution of India",
  description: "An English description", citation: "Official Citation 7",
  category: "JUDGMENT", display_document_type: "statutory_provision",
};
const second = {
  id: 9, doc_id: "local-9", title: "Second document", description: "Second description",
  display_document_type: "judgment",
};
function search() {
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "property law" } });
  fireEvent.click(screen.getByRole("button", { name: "citizen.researchPage.search" }));
}

beforeEach(() => {
  mockLanguage = "en";
  jest.resetAllMocks();
});

test("waits for an accepted Tamil conversion before searching", async () => {
  mockLanguage = "ta";
  let complete;
  transliterateText.mockImplementation(() => new Promise((resolve) => { complete = resolve; }));
  searchResearchCases.mockResolvedValue({ data: { results: [] } });
  render(<CitizenLegalResearchPage />);

  fireEvent.change(screen.getByRole("textbox"), { target: { value: "kudumba vanmurai" } });
  fireEvent.click(screen.getByRole("button", { name: "transliteration.convert" }));
  const submit = screen.getByRole("button", { name: "citizen.researchPage.search" });
  expect(submit.disabled).toBe(true);
  fireEvent.submit(submit.closest("form"));
  expect(searchResearchCases).not.toHaveBeenCalled();

  await act(async () => complete({ data: { transliterated_text: "குடும்ப வன்முறை" } }));
  expect(submit.disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "transliteration.accept" }));
  expect(submit.disabled).toBe(false);
  fireEvent.click(submit);
  await waitFor(() => expect(searchResearchCases).toHaveBeenCalledWith(
    "குடும்ப வன்முறை", { originalQuery: "kudumba vanmurai" },
  ));
});

test("renders English results and a corrected statute label without calling translation", async () => {
  searchResearchCases.mockResolvedValue({ data: { results: [first] } });
  render(<CitizenLegalResearchPage />);
  search();
  await screen.findByText(first.title);
  expect(screen.getByText("legalSearchOutput.types.statutory_provision")).toBeTruthy();
  expect(screen.getByText(first.citation)).toBeTruthy();
  expect(translateResultText).not.toHaveBeenCalled();
});

test("rapid language switching preserves order, query, source metadata and navigation", async () => {
  searchResearchCases.mockResolvedValue({ data: { results: [first, second] } });
  let finishTamil;
  translateResultText.mockImplementation((texts, language) => (
    language === "ta" ? new Promise((resolve) => { finishTamil = () => resolve(texts.map((x) => "Tamil " + x)); })
      : Promise.resolve(texts.map((x) => "Hindi " + x))
  ));
  const { rerender } = render(<CitizenLegalResearchPage />);
  search();
  await screen.findByText(first.title);

  mockLanguage = "ta";
  rerender(<CitizenLegalResearchPage />);
  await waitFor(() => expect(finishTamil).toBeDefined());
  mockLanguage = "hi";
  rerender(<CitizenLegalResearchPage />);
  await act(async () => finishTamil());

  await screen.findByRole("heading", { name: "Hindi " + second.title });
  const headings = screen.getAllByRole("heading", { level: 2 }).map((element) => element.textContent);
  expect(headings).toEqual(["Hindi " + first.title, "Hindi " + second.title]);
  expect(screen.queryByText("Tamil " + first.title)).toBeNull();
  expect(screen.getByText(first.title)).toBeTruthy();
  expect(screen.getByText(first.citation)).toBeTruthy();
  expect(screen.getByRole("textbox").value).toBe("property law");
  expect(searchResearchCases).toHaveBeenCalledTimes(1);
  expect(translateResultText).toHaveBeenCalledTimes(3);
  expect(translateResultText.mock.calls[1][2]).toContain(first.citation);

  fireEvent.click(screen.getByRole("button", { name: "legalSearchOutput.original" }));
  expect(screen.getByRole("heading", { name: first.title })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "legalSearchOutput.translated" }));
  await screen.findByRole("heading", { name: "Hindi " + first.title });
  expect(translateResultText).toHaveBeenCalledTimes(3);
  fireEvent.click(screen.getAllByRole("button", { name: "legalSearchOutput.viewDocument" })[0]);
  expect(mockNavigate).toHaveBeenCalledWith("/research/case/local-7", {
    state: { fromCitizenResearch: true },
  });
});

test("keeps source content visible if translation fails", async () => {
  mockLanguage = "ta";
  searchResearchCases.mockResolvedValue({ data: { results: [first] } });
  translateResultText.mockRejectedValue(new Error("unavailable"));
  render(<CitizenLegalResearchPage />);
  search();
  await screen.findByText("legalSearchOutput.unavailable");
  expect(screen.getByRole("heading", { name: first.title })).toBeTruthy();
  expect(screen.getByText(first.description)).toBeTruthy();
});
