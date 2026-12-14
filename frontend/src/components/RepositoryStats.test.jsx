import { fireEvent, render, screen } from "@testing-library/react";
import api from "../api/axios";
import RepositoryStats from "./RepositoryStats";
import en from "../i18n/translations/en.json";
import hi from "../i18n/translations/hi.json";
import ta from "../i18n/translations/ta.json";

jest.mock("../api/axios", () => ({ get: jest.fn() }));
jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: key => key, i18n: { resolvedLanguage: "en" } }),
}));

test("refresh recovers from an unavailable endpoint and shows recorded totals", async () => {
  api.get.mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce({ data: { data: {
    indexed: 8, acquired: 10, pending: 1, failed: 1, chunks: 5643, aliases: 0,
    duplicatesSkipped: null, syncState: "never", courts: [{value:"Example Court", count: 10}],
    categories: [{value:"ACT", count:10}], years: [],
  }}});
  render(<RepositoryStats />);
  fireEvent.click(screen.getByText("repoStats.title"));
  await screen.findByText("repoStats.error");
  fireEvent.click(screen.getByText("repoStats.refresh"));
  await screen.findByText("Example Court");
  expect(screen.getByText("5,643")).toBeTruthy();
  expect(screen.getByText("repoStats.never")).toBeTruthy();
  expect(api.get).toHaveBeenCalledTimes(2);
});

test("all three languages have the same analytics keys", () => {
  for (const lang of [ta, hi]) {
    expect(Object.keys(lang.repoStats).sort()).toEqual(Object.keys(en.repoStats).sort());
    expect(lang.repoStats.title).not.toEqual(en.repoStats.title);
  }
});

test("credits the open source only for a matching public PDF", () => {
  const OpenCourtSource = require("./OpenCourtSource").default;
  const doc = {source: "dattam_high", document_url: "https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2024/result.pdf"};
  const { rerender } = render(<OpenCourtSource doc={doc} />);
  expect(screen.getByText("repoStats.publicPdf").getAttribute("href")).toBe(doc.document_url);
  expect(screen.getByText("CC BY 4.0")).toBeTruthy();
  rerender(<OpenCourtSource doc={{ ...doc, source: "upload" }} />);
  expect(screen.queryByText("CC BY 4.0")).toBeNull();
});
