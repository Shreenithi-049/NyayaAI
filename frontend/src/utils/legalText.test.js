import { legalText, normalizeLegalResponse } from "./legalText";
import { caseReaderId, documentParagraphs } from "./documentReader";

test("cleans nested highlights and preserves literal comparisons and legal citations", () => {
  expect(legalText("&lt;b&gt;A&lt;/b&gt; &amp; B &#167; 2")).toBe("A & B § 2");
  expect(legalText("<p>2 < 4</p><p>AIR 1973 SC 1461</p><script>alert(1)</script>"))
    .toBe("2 < 4\n\nAIR 1973 SC 1461");
  const data = { results: [{ title: "<b>Title</b>", source_url: "a&amp;b" }] };
  normalizeLegalResponse({ config: { url: "/research/search" }, data });
  expect(data.results[0]).toEqual({ title: "Title", source_url: "a&amp;b" });
});

test("distinguishes legacy keys, external cases and reader IDs", () => {
  expect(["local-9","257876","ik-257876","../9"].map(caseReaderId)).toEqual(["9","ik-257876","ik-257876",null]);
});

test("every paragraph and segment survives long document pagination", () => {
  const lines = Array.from({length: 3200}, (_, i) => (i + 1) + ". " + "Judgment ".repeat(90));
  const rows = documentParagraphs(lines.join("\n\n"));
  expect(rows.map(row => row.marker + row.parts.map(part => part.value).join(""))).toEqual(lines);
});
