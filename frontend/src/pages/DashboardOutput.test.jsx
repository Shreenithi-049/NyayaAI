import { fireEvent, render, screen } from "@testing-library/react";
import CitizenCaseAnalysisPage from "./citizen/CitizenCaseAnalysisPage";
import { JudgeCaseLawSynthesisPage } from "./judge/JudicialIntelligencePages";
import { LawyerToolPage } from "./lawyer/LawyerResearchShared";
import { uploadDocument } from "../services/documentService";
import { synthesizeCaseLaw } from "../services/judgeService";
import { advancedResearch, getCaseBrief } from "../services/lawyerService";
import { translateResultText } from "../services/researchService";

let mockLanguage = "ta";
jest.mock("react-router-dom", () => ({
  Link: ({ to, children }) => <a href={to}>{children}</a>,
}), { virtual: true });

test("advanced results use local IDs and never use provider IDs as local IDs or offer missing text for examination", async () => {
  mockLanguage = "en";
  const local = { origin: "local", id: "900", reader_id: 12, has_full_text: true,
    case_name: "A v B", important_paragraph: { text: "Passage" } };
  advancedResearch.mockResolvedValue({ data: { data: { relevant_judgments: [
    local, { ...local, id: "901", origin: "live", source_citation: { indian_kanoon_id: "901" } },
    { ...local, id: "902", reader_id: null, has_full_text: false },
    { ...local, id: "903", reader_id: 13, has_full_text: false },
  ] } } });
  render(<LawyerToolPage type="advanced" />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Case record" } });
  fireEvent.click(screen.getByRole("button", { name: "lawyer.tools.runAnalysis" }));
  await screen.findByText("lawyer.tools.results.viewExcerpt");
  expect(screen.queryByRole("link", {name:"lawyer.tools.websiteSearch"})).toBeNull();
  const links = screen.getAllByRole("link").filter(link => link.href.includes("/documents/"));
  expect(links.map(link => link.getAttribute("href"))).toEqual([
    "/documents/12/read", "/documents/12/read?examine=1", "/documents/ik-901/read", "/documents/ik-901/read?examine=1", "/documents/13/read",
  ]);
  expect(screen.getAllByText("lawyer.tools.results.unavailable")).toHaveLength(1);
});
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key) => key }) }));
jest.mock("../context/LanguageContext", () => ({ useLanguage: () => ({ language: mockLanguage }) }));
jest.mock("../components/TransliterationBar", () => () => null);
jest.mock("../services/documentService", () => ({ uploadDocument: jest.fn() }));
jest.mock("../services/judgeService", () => ({ synthesizeCaseLaw: jest.fn() }));
jest.mock("../services/lawyerService", () => ({ advancedResearch: jest.fn(), getCaseBrief: jest.fn() }));
jest.mock("../services/researchService", () => ({
  queueTextTranslation: (run) => Promise.resolve().then(run),
  translateResultText: jest.fn(),
}));

beforeEach(() => {
  jest.resetAllMocks();
  mockLanguage = "ta";
});

test("Citizen analysis displays and translates the upload response summary", async () => {
  uploadDocument.mockResolvedValue({ data: { data: {
    uploaded_document: { title: "Source document", summary: "Source summary.", category: "ACT" },
    similar_cases: [],
  } } });
  translateResultText.mockImplementation(async (texts) =>
    texts.map((text) => text === "Source document" ? "மூல ஆவணம்" : "மூலச் சுருக்கம்."));
  const { container } = render(<CitizenCaseAnalysisPage />);
  fireEvent.change(container.querySelector('input[type="file"]'), {
    target: { files: [new File(["document"], "record.pdf", { type: "application/pdf" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "citizen.caseAnalysisPage.caseTypes.civil" }));
  fireEvent.click(screen.getByRole("button", { name: "citizen.caseAnalysisPage.analyseDocument" }));
  await screen.findByText("மூலச் சுருக்கம்.");
  expect(screen.getByText("மூல ஆவணம்")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "legalSearchOutput.original" }));
  expect(screen.getByText("Source document")).toBeTruthy();
  expect(translateResultText.mock.calls.every(call => call[3] === true)).toBe(true);
  expect(screen.queryByText("citizen.caseAnalysisPage.similarCases")).toBeNull();
});

test("Lawyer advanced report translates a returned position without touching statutory references", async () => {
  mockLanguage = "hi";
  advancedResearch.mockResolvedValue({ data: { data: {
    research_summary: { legal_position: "The report discusses the record.", applicable_laws: ["Section 12(3)(a)"] },
    relevant_judgments: [],
  } } });
  translateResultText.mockResolvedValue(["रिपोर्ट अभिलेख पर चर्चा करती है।"]);
  render(<LawyerToolPage type="advanced" />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Case record" } });
  fireEvent.click(screen.getByRole("button", { name: "lawyer.tools.runAnalysis" }));
  await screen.findByText("रिपोर्ट अभिलेख पर चर्चा करती है।");
  expect(screen.getByText("Section 12(3)(a)")).toBeTruthy();
  expect(advancedResearch).toHaveBeenCalledTimes(1);
});

test("Judge synthesis keeps timeline titles and toggles the original without another run", async () => {
  synthesizeCaseLaw.mockResolvedValue({ data: { data: {
    timeline: [{ case: "A v B", year: 2023, event: "The court reviewed the record." }],
    common_legal_principles: [], conflicting_views: [], current_legal_position: "The review is complete.",
  } } });
  translateResultText.mockResolvedValue(["நீதிமன்றம் ஆவணத்தை ஆய்வு செய்தது.", "ஆய்வு நிறைவடைந்தது."]);
  render(<JudgeCaseLawSynthesisPage />);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Review of evidence" } });
  fireEvent.click(screen.getByRole("button", { name: "judge.ui.synthesis.synthesize" }));
  await screen.findByText("ஆய்வு நிறைவடைந்தது.");
  expect(screen.getByText("A v B")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "legalSearchOutput.original" }));
  expect(screen.getByText("The review is complete.")).toBeTruthy();
  expect(synthesizeCaseLaw).toHaveBeenCalledTimes(1);
});

test("brief disambiguates overlapping identifiers and retains source entities", async () => {
  mockLanguage = "en";
  getCaseBrief.mockRejectedValueOnce({ response: { status: 409 } }).mockResolvedValueOnce({
    data: { data: {
      case_information: { case_name: "Fixture order" },
      entities: [{ kind: "COURT", value: "Fixture Tribunal", uncertain: true }],
      final_decision: "The appeal is dismissed.",
    } },
  });
  render(<LawyerToolPage type="brief" />);
  fireEvent.click(screen.getByRole("button", { name: "lawWorkspace.brief" }));
  const input = screen.getByLabelText("lawWorkspace.identifier");
  fireEvent.change(input, { target: { value: "1234" } });
  fireEvent.submit(input.form);
  await screen.findByText("lawWorkspace.ambiguous");
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "local-" } });
  fireEvent.submit(input.form);
  await screen.findByText(/Fixture Tribunal/);
  expect(getCaseBrief).toHaveBeenLastCalledWith("local-1234");
  expect(screen.getByText("lawWorkspace.reviewEntity")).toBeTruthy();
  expect(screen.getByText("The appeal is dismissed.")).toBeTruthy();
});
