import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import api from "../../api/axios";
import CitizenAskQuestionPage from "./CitizenAskQuestionPage";
import { sendCitizenChat } from "../../services/citizenChatService";

jest.mock("../../api/axios", () => ({ post: jest.fn() }));
jest.mock("../../context/LanguageContext", () => ({ useLanguage: () => ({ language: "en" }) }));
jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key) => key, i18n: { resolvedLanguage: "en" } }),
}));
jest.mock("../../components/TransliterationBar", () => () => null);
jest.mock("../../services/citizenChatService", () => ({ sendCitizenChat: jest.fn() }));

const inputLabel = "citizen.questionPage.placeholder";
const sendLabel = "citizen.questionPage.send";

function submit(question) {
  fireEvent.change(screen.getByRole("textbox", { name: inputLabel }), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: sendLabel }));
}

beforeEach(() => {
  sendCitizenChat.mockReset();
  HTMLElement.prototype.scrollIntoView = jest.fn();
});

test("sends completed history and renders the server's citation metadata", async () => {
  sendCitizenChat.mockResolvedValueOnce({
    language: "en", status: "general", paragraphs: [{ text: "First answer", source_ids: [] }], sources: [],
  }).mockResolvedValueOnce({
    language: "ta", status: "supported", paragraphs: [{ text: "இரண்டாவது பதில்", source_ids: ["S1"] }],
    sources: [{ id: "S1", quotes: ["Exact source words"], title: "Example v Example", citation: "Sample 1", url: "https://example.com" },
      { id: "S2", quotes: [], title: "Reader source", url: "https://indiankanoon.org/doc/123/" }],
  });
  render(<CitizenAskQuestionPage />);
  submit("First question");
  await screen.findByText("First answer");
  submit("What about remedies?");
  expect(await screen.findByText("Sample 1")).toBeTruthy();
  expect(screen.getByText("Exact source words")).toBeTruthy();
  expect(screen.queryByAltText(/Indian Kanoon/i)).toBeNull();
  expect(screen.getByRole("link", { name: "Reader source" }).getAttribute("href")).toBe("/documents/ik-123/read?examine=1");
  expect(screen.getByRole("link", { name: "Example v Example" }).getAttribute("href")).toBe("https://example.com");
  expect(sendCitizenChat.mock.calls[1][0]).toEqual({
    question: "What about remedies?", locale: "en",
    history: [{ role: "user", content: "First question" }, { role: "assistant", content: "First answer" }],
  });
});

test("retries a failed turn without duplicating the question", async () => {
  sendCitizenChat.mockRejectedValueOnce({ response: { status: 429 } }).mockResolvedValueOnce({
    language: "en", status: "limited", paragraphs: [], sources: [],
  });
  render(<CitizenAskQuestionPage />);
  submit("Retry this question");
  const retry = await screen.findByRole("button", { name: "citizen.questionPage.chatRetry" });
  fireEvent.click(retry);
  await waitFor(() => expect(sendCitizenChat).toHaveBeenCalledTimes(2));
  await screen.findByText("citizen.questionPage.chatlimited");
  expect(screen.getAllByText("Retry this question")).toHaveLength(1);
});

test("keeps private passages and local turns out of a topic switch and resets history", async () => {
  api.post.mockResolvedValueOnce({ data: { matches: { S1: { start: 0, end: 6, text: "Secret" } } } });
  sendCitizenChat.mockResolvedValue({ language: "en", status: "general", paragraphs: [{ text: "Hello", source_ids: [] }], sources: [] });
  const upload = { review_text: "Secret text", uploaded_document: { category: "JUDGMENT", title: "Private" } };
  render(<CitizenAskQuestionPage documentContext={{ upload, language: "en" }} />);
  submit("What is the decision?");
  await screen.findAllByText("Secret");
  expect(sendCitizenChat).not.toHaveBeenCalled();
  submit("Hi");
  await screen.findByText("Hello");
  expect(sendCitizenChat.mock.calls[0][0]).toEqual({ question: "Hi", history: [], locale: "en" });
  expect(screen.queryByText("citizen.questionPage.disclaimer")).toBeNull();
  fireEvent.click(screen.getByText("citizen.questionPage.reset"));
  expect(screen.queryByText("Secret")).toBeNull();
  submit("Hello");
  await waitFor(() => expect(sendCitizenChat).toHaveBeenCalledTimes(2));
  expect(sendCitizenChat.mock.calls[1][0].history).toEqual([]);
});
