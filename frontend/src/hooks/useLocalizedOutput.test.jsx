import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import OutputLanguageControl from "../components/OutputLanguageControl";
import { DOCUMENT_PROSE, DRAFT_PROSE, JUDICIAL_REPORT_PROSE, LAWYER_REPORT_PROSE, DISCOVERY_PROSE } from "../config/outputProse";
import { translateResultText } from "../services/researchService";
import { useLocalizedOutput } from "./useLocalizedOutput";

let mockLanguage = "ta";
jest.mock("../context/LanguageContext", () => ({ useLanguage: () => ({ language: mockLanguage }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key) => key }) }));
jest.mock("../services/researchService", () => {
  let lane = Promise.resolve();
  return {
    queueTextTranslation(run) {
      const next = lane.then(run);
      lane = next.catch(() => {});
      return next;
    },
    translateResultText: jest.fn(),
  };
});

function Report({ data, fields, enabled }) {
  const output = useLocalizedOutput(data, fields, enabled);
  return <>
    <OutputLanguageControl output={output} />
    <pre data-testid="report">{JSON.stringify(output.data)}</pre>
  </>;
}

function value() {
  return JSON.parse(screen.getByTestId("report").textContent);
}

beforeEach(() => {
  mockLanguage = "ta";
  translateResultText.mockReset();
});

test.each([
  ["Citizen", DOCUMENT_PROSE, { document: { description: "Read the evidence." } }, (data) => data.document.description],
  ["Lawyer", LAWYER_REPORT_PROSE, { primary_authority: { legal_principle: "Read the evidence." } }, (data) => data.primary_authority.legal_principle],
  ["Judge", JUDICIAL_REPORT_PROSE, { flow: [{ content: "Read the evidence." }] }, (data) => data.flow[0].content],
  ["Discovery", DISCOVERY_PROSE, { about: "Read the evidence." }, (data) => data.about],
])("translates %s prose while retaining metadata and the original response", async (_role, fields, body, read) => {
  const source = { ...body, title: "A v B", citation: "2024 INSC 12", court: "Supreme Court of India", id: 19 };
  translateResultText.mockImplementation(async (texts) => texts.map((text) => ({
    "Read the evidence.": "ஆதாரத்தைப் படியுங்கள்.",
    "A v B": "A எதிர் B",
    "Supreme Court of India": "இந்திய உச்ச நீதிமன்றம்",
  })[text]));
  render(<Report data={source} fields={fields} />);
  await waitFor(() => expect(read(value())).toBe("ஆதாரத்தைப் படியுங்கள்."));
  expect(translateResultText).toHaveBeenCalledWith(expect.arrayContaining(["Read the evidence."]), "ta",
    fields.includes("display_title") ? ["A", "B"] : []);
  if (fields.includes("display_title")) expect(value().display_court).toBe("இந்திய உச்ச நீதிமன்றம்");
  expect(value()).toMatchObject({ title: source.title, citation: source.citation, court: source.court, id: source.id });
  expect(read(source)).toBe("Read the evidence.");
  fireEvent.click(screen.getByRole("button", { name: "legalSearchOutput.original" }));
  expect(read(value())).toBe("Read the evidence.");
  fireEvent.click(screen.getByRole("button", { name: "legalSearchOutput.translated" }));
  await waitFor(() => expect(read(value())).toBe("ஆதாரத்தைப் படியுங்கள்."));
  expect(translateResultText).toHaveBeenCalledTimes(1);
});

test("passes official references to the local service and retains original editing fields", async () => {
  const draft = { parties: [{ name: "Anita Devi" }], sections: [{ content: "Anita Devi requests review." }] };
  translateResultText.mockResolvedValue(["Anita Devi ஆய்வு கோருகிறார்."]);
  const { rerender } = render(<Report data={draft} fields={DRAFT_PROSE} enabled />);
  await waitFor(() => expect(value().sections[0].content).toContain("ஆய்வு"));
  expect(translateResultText).toHaveBeenCalledWith(["Anita Devi requests review."], "ta", ["Anita Devi"]);
  rerender(<Report data={draft} fields={DRAFT_PROSE} enabled={false} />);
  expect(value()).toEqual(draft);
});

test("ignores stale translations after a locale switch and skips existing target text", async () => {
  const source = { summary: "English summary.", description: "हिन्दी विवरण।" };
  let release;
  translateResultText.mockImplementationOnce((texts) => new Promise((resolve) => {
    release = () => resolve(texts.map(() => "பழைய உரை"));
  })).mockResolvedValueOnce(["हिन्दी सारांश।"]);
  const { rerender } = render(<Report data={source} fields={DOCUMENT_PROSE} />);
  await waitFor(() => expect(release).toBeDefined());
  mockLanguage = "hi";
  rerender(<Report data={source} fields={DOCUMENT_PROSE} />);
  await act(async () => release());
  await waitFor(() => expect(value().summary).toBe("हिन्दी सारांश।"));
  expect(value().description).toBe(source.description);
  expect(translateResultText).toHaveBeenLastCalledWith(["English summary."], "hi", []);
});

test("shows original prose when local translation fails", async () => {
  translateResultText.mockRejectedValue(new Error("Unavailable"));
  const source = { description: "English description." };
  render(<Report data={source} fields={DOCUMENT_PROSE} />);
  await screen.findByRole("status", { name: "" });
  await screen.findByText("legalSearchOutput.unavailable");
  expect(value()).toEqual(source);
});

test("a rejected line keeps its original and retry only requests the missing passage", async () => {
  const source = { summary: "First line.\nSecond line.\nThird line." };
  const problem = { response: { status: 503 } };
  translateResultText.mockRejectedValueOnce(problem).mockResolvedValueOnce(["முதல் வரி."])
    .mockRejectedValueOnce(problem).mockResolvedValueOnce(["மூன்றாவது வரி."])
    .mockResolvedValueOnce(["இரண்டாவது வரி."]);
  render(<Report data={source} fields={DOCUMENT_PROSE} />);
  await waitFor(() => expect(value().summary).toBe("முதல் வரி.\nSecond line.\nமூன்றாவது வரி."));
  fireEvent.click(screen.getByRole("button", { name: "legalSearchOutput.retry" }));
  await waitFor(() => expect(value().summary).toBe("முதல் வரி.\nஇரண்டாவது வரி.\nமூன்றாவது வரி."));
  expect(translateResultText).toHaveBeenLastCalledWith(["Second line."], "ta", []);
});

test("changing language exits original mode", async () => {
  const data = { summary: "Evidence supplied." };
  translateResultText.mockResolvedValueOnce(["சான்று"]).mockResolvedValueOnce(["साक्ष्य"]);
  const { rerender } = render(<Report data={data} fields={DOCUMENT_PROSE} />);
  await waitFor(() => expect(value().summary).toBe("சான்று"));
  fireEvent.click(screen.getByText("legalSearchOutput.original"));
  expect(value()).toEqual(data);
  mockLanguage = "hi";
  rerender(<Report data={data} fields={DOCUMENT_PROSE} />);
  await waitFor(() => expect(value().summary).toBe("साक्ष्य"));
});
