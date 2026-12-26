import { act, render, screen, fireEvent } from "@testing-library/react";
jest.mock("react-router-dom", () => ({
  Link: ({ children }) => children, useLocation: () => ({ pathname: "/find-lawyer", search: "" }),
}), { virtual: true });
import FindLawyerPage from "./FindLawyerPage";
import { searchCitizenLawyers } from "../../services/citizenLawyerService";

jest.mock("../../services/citizenLawyerService", () => ({ searchCitizenLawyers: jest.fn() }));
let mockLocale = "ta";
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: key => key, i18n: { language: mockLocale } }) }));
jest.mock("../../hooks/useLocalizedOutput", () => ({ useLocalizedOutput: data => ({ data }) }));
jest.mock("../../components/OutputLanguageControl", () => () => null);

test("court records are distinct from verified profiles and clear on the next search", async () => {
  searchCitizenLawyers.mockResolvedValueOnce({ data: {
    results: [], total: 0, searchTranslation: "land fraud",
    relatedCases: [{ cnr: "TEST000000000001", court: "Example", advocates: ["Example Counsel"] }]
  }}).mockResolvedValueOnce({ data: { results: [], total: 0, relatedCases: [] } });
  render(<FindLawyerPage />);
  fireEvent.change(screen.getByLabelText("legalSearchOutput.issueField"), { target: { value: "nila mosadi" } });
  const button = screen.getByText("citizen.lawyerSearchPage.search");
  fireEvent.click(button);
  await screen.findByText("discovery.recordOnly");
  expect(searchCitizenLawyers).toHaveBeenCalledWith(expect.objectContaining({ locale: "ta", legal_issue: "nila mosadi" }));
  expect(screen.queryByText("land fraud")).toBeNull();
  expect(screen.getByText(/Example Counsel/)).toBeTruthy();
  expect(screen.queryByText("citizen.lawyerSearchPage.resultCount")).toBeNull();
  fireEvent.click(button);
  await screen.findByText("discovery.emptyList");
  expect(screen.queryByText(/Example Counsel/)).toBeNull();
});

test("same-name appearances stay attached to separate cases without a contact claim", async () => {
  const appearances = ["TEST000000000001", "TEST000000000002"].map(cnr => ({
    name: "Synthetic Counsel", cnr, court: "Fixture Court", verification: "court_record",
    verified: false, contactVerified: false,
  }));
  searchCitizenLawyers.mockResolvedValueOnce({ data: { results: [], total: 0, appearances } });
  render(<FindLawyerPage />);
  fireEvent.change(screen.getByLabelText("legalSearchOutput.issueField"), { target: { value: "partition" } });
  fireEvent.click(screen.getByText("citizen.lawyerSearchPage.search"));
  await screen.findByText("discovery.recordOnly");
  expect(screen.getAllByText("Synthetic Counsel")).toHaveLength(1);
  for (const { cnr } of appearances) expect(screen.getByText(new RegExp(cnr))).toBeTruthy();
  expect(screen.queryByText("citizen.lawyerSearchPage.viewProfile")).toBeNull();
});

test("continues beyond an empty page and keeps coverage internal", async () => {
  searchCitizenLawyers.mockResolvedValueOnce({data:{
    checkedCases:25, retrievedCases:25, searchDepth:1, budgetReached:true,
    continuation:"next", hasMore:true, moreAvailable:true, results:[], appearances:[]
  }}).mockResolvedValueOnce({data:{
    checkedCases:49, retrievedCases:50, searchDepth:2, exhausted:true,
    results:[], appearances:[{cnr:"TEST000000000027",name:"Second Page Counsel",evidence:"Property partition"}]
  }});
  render(<FindLawyerPage />);
  fireEvent.change(screen.getByLabelText("legalSearchOutput.issueField"),{target:{value:"partition"}});
  fireEvent.click(screen.getByText("citizen.lawyerSearchPage.search"));
  fireEvent.click(await screen.findByText("discovery.load"));
  expect(await screen.findByText("Second Page Counsel")).toBeTruthy();
  expect(screen.queryByText("49")).toBeNull();
  expect(screen.queryByText("discovery.exhausted")).toBeNull();
  expect(screen.queryByText("discovery.load")).toBeNull();
  expect(searchCitizenLawyers).toHaveBeenLastCalledWith(expect.objectContaining({continuation:"next"}));
});

test("edits and language changes invalidate pending results", async () => {
  let resolve;
  searchCitizenLawyers.mockImplementationOnce(() => new Promise(done => {resolve = done;}));
  const {rerender} = render(<FindLawyerPage />);
  const field = screen.getByLabelText("legalSearchOutput.issueField");
  fireEvent.change(field,{target:{value:"partition"}});
  fireEvent.click(screen.getByText("citizen.lawyerSearchPage.search"));
  fireEvent.change(field,{target:{value:"employment"}});
  mockLocale = "hi";
  rerender(<FindLawyerPage />);
  await act(async () => resolve({data:{checkedCases:25,hasMore:true,continuation:"stale"}}));
  expect(screen.queryByText("discovery.load")).toBeNull();
  mockLocale = "ta";
});
