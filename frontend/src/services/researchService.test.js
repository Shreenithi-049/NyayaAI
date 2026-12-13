import api from "../api/axios";
import { getCaseDetail, searchResearchCases, translateResultText } from "./researchService";

jest.mock("../api/axios", () => ({ get: jest.fn(), post: jest.fn() }));

beforeEach(() => jest.resetAllMocks());

test("keeps Latin-script retrieval on the legacy route", async () => {
  api.get.mockResolvedValue({ data: { results: [] } });
  await searchResearchCases("property law", { queryLanguage: "ta" });
  expect(api.get).toHaveBeenCalledWith("/research/search", {
    timeout: 45000,
    params: { query: "property law", query_language: "en" },
  });
  expect(api.post).not.toHaveBeenCalled();
});

test.each([["சொத்து சட்டம்", "ta"], ["संपत्ति कानून", "hi"]])(
  "uses multilingual retrieval for %s while preserving order and identifiers", async (query, language) => {
    api.post.mockResolvedValue({ data: { results: [
      { document_id: 14, doc_id: "local-14", title: "English case", similarity_percent: 80 },
      { document_id: 3, doc_id: "local-3", title: "Another case", similarity_percent: 75 },
    ] } });
    const response = await searchResearchCases(query);
    expect(api.post).toHaveBeenCalledWith(
      "/research/multilingual-search", { query, query_language: language }, { timeout: 45000 },
    );
    expect(response.data.results.map((item) => [item.id, item.doc_id, item.title])).toEqual([
      [14, "local-14", "English case"], [3, "local-3", "Another case"],
    ]);
  },
);

test("bounds case-detail requests and passes through cancellation", async () => {
  const { signal } = new AbortController();
  await getCaseDetail("local-26", { signal });
  expect(api.get).toHaveBeenCalledWith("/research/case/local-26", { timeout: 30000, signal });
});

test("rejects a translation payload for a different locale", async () => {
  api.post.mockResolvedValue({ data: { target_language: "ta", translations: ["translation"] } });
  await expect(translateResultText(["English"], "hi", [])).rejects.toThrow("Invalid translation response");
});
