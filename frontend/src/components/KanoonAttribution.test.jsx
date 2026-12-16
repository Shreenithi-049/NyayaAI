import { hasProviderData, containsProviderData, providerDocumentId } from "./KanoonAttribution";
import { openCourt } from "./OpenCourtSource";

test("open judgments and private uploads do not trigger provider branding", () => {
  const open = { id: 164, source: "dattam_high", document_url: "https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2023/example.pdf" };
  expect(openCourt(open)).toBe("high");
  expect(hasProviderData(open)).toBe(false);
  expect(hasProviderData({ id: 9, source: "upload", external_id: "456" })).toBe(false);
  expect(containsProviderData({ decision: { id: 4, origin: "live" } })).toBe(false);
  expect(openCourt({ ...open, document_url: "https://example.org/file" })).toBeNull();
});

test("recognizes actual provider references even in local copies", () => {
  const url = "https://indiankanoon.org/doc/257876/";
  expect(providerDocumentId(url)).toBe("257876");
  expect(providerDocumentId("https://indiankanoon.org.example.com/doc/1/")).toBeUndefined();
  expect(hasProviderData({ source: "local", document_url: url })).toBe(true);
  expect(containsProviderData({ sources: [{ reader_id: "ik-257876" }] })).toBe(true);
  expect(hasProviderData({ provider: "indian_kanoon" })).toBe(true);
});
