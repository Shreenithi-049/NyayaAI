import { render, screen, fireEvent } from "@testing-library/react";
import DocumentIntelligence from "./DocumentIntelligence";
import api from "../api/axios";

jest.mock("../api/axios", () => ({ post: jest.fn() }));

test.each([
  ["CIVILIAN", "en", "Examine document", "The appeal is dismissed."],
  ["LAWYER", "ta", "ஆவணத்தை ஆய்வு செய்", "மேல்முறையீடு தள்ளுபடி செய்யப்படுகிறது."],
  ["JUDGE", "hi", "दस्तावेज़ जाँचें", "अपील खारिज की जाती है।"],
])("%s renders %s passages with original text", async (role, language, action, display) => {
  const original = "The appeal is dismissed.";
  api.post.mockResolvedValueOnce({ data: {
    mode: "rules", role, sources: { S0: { text: original, start: 0, end: original.length, display } },
    sections: { decision: ["S0"] }, parties: {}, evidence: [], entities: [],
  } });
  render(<DocumentIntelligence id={42} language={language} />);
  fireEvent.click(screen.getByText(action));
  expect((await screen.findAllByText(display)).length).toBeGreaterThan(0);
  expect(screen.getByText(original, { selector: "blockquote" })).toBeTruthy();
  expect(api.post).toHaveBeenCalledWith("/documents/42/intelligence", expect.objectContaining({ language }), expect.anything());
});
