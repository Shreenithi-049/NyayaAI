import { render, screen, fireEvent } from "@testing-library/react";
jest.mock("react-router-dom", () => ({
  Link: ({ children }) => children, useLocation: () => ({ pathname: "/find-lawyer", search: "" }),
}), { virtual: true });
import FindLawyerPage from "./FindLawyerPage";
import { searchCitizenLawyers } from "../../services/citizenLawyerService";

jest.mock("../../services/citizenLawyerService", () => ({ searchCitizenLawyers: jest.fn() }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: key => key, i18n: { language: "ta" } }) }));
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
  await screen.findByText("legalSearchOutput.identityLimit");
  expect(searchCitizenLawyers).toHaveBeenCalledWith(expect.objectContaining({ locale: "ta", legal_issue: "nila mosadi" }));
  expect(screen.getByText("land fraud")).toBeTruthy();
  expect(screen.getByText(/Example Counsel/)).toBeTruthy();
  expect(screen.queryByText("citizen.lawyerSearchPage.resultCount")).toBeNull();
  fireEvent.click(button);
  await screen.findByText("legalSearchOutput.noAdvocates");
  expect(screen.queryByText(/Example Counsel/)).toBeNull();
});
