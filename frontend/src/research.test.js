import { vi } from "vitest";
import { citation, discover, doiUrl, normalizeWork, paperSearchUrl, paperSourceUrl, safeUrl } from "./research";

const work = {
  DOI: "10.1000/research",
  title: ["Real research"],
  author: [{ given: "Ada", family: "Lovelace" }],
  published: { "date-parts": [[2025]] },
  "container-title": ["Science"],
  type: "journal-article",
  publisher: "Research Press",
  abstract: "<jats:p>Publisher evidence.</jats:p>",
  "is-referenced-by-count": 12,
};
test("normalizes publisher evidence and preserves missing abstract", () => {
  const paper = normalizeWork(work);
  expect(paper.abstract).toBe("Publisher evidence.");
  expect(paper.authors).toEqual(["Ada Lovelace"]);
  expect(paper.year).toBe(2025);
  expect(paper.publishedDate).toBe("2025");
  expect(paper.type).toBe("journal-article");
  expect(paper.publisher).toBe("Research Press");
  expect(normalizeWork({ DOI: "10.1000/a" }).abstract).toBe("");
});
test("malformed optional publisher metadata does not break the result list", () => {
  expect(normalizeWork(null).id).toBe("");
  const paper = normalizeWork({
    DOI: "10.1000/test",
    author: {},
    link: null,
    "is-referenced-by-count": "not a number",
  });
  expect(paper.authors).toEqual([]);
  expect(paper.citations).toBe(0);
});
test("rejects unsafe source and PDF URLs", () => {
  for (const url of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "/relative",
    "not a URL",
  ])
    expect(safeUrl(url)).toBe("");
  expect(safeUrl("https://doi.org/10.1000/research")).toContain(
    "https://doi.org/",
  );
});
test("exports distinct citation styles and escapes BibTeX braces", () => {
  const paper = normalizeWork(work);
  expect(citation(paper, "APA")).toContain("(2025)");
  expect(citation(paper, "IEEE", 3)).toMatch(/^\[3\]/);
  expect(citation(paper, "MLA")).toContain("“Real research.”");
  expect(
    citation({ ...paper, title: "A {title} \\ command" }, "BibTeX"),
  ).toContain("title = {A title  command}");
});
test("encodes filters, author query and pagination in upstream request", async () => {
  global.fetch = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ message: { items: [work], "total-results": 42 } }),
  });
  const data = await discover("Ada & graphs", {
    field: "author",
    year: "2024",
    sort: "citations",
    page: 2,
  });
  const url = new URL(global.fetch.mock.calls[0][0]);
  expect(url.searchParams.get("query.author")).toBe("Ada & graphs");
  expect(url.searchParams.get("filter")).toBe("from-pub-date:2024-01-01");
  expect(url.searchParams.get("offset")).toBe("12");
  expect(data.total).toBe(42);
  expect(data.papers[0].title).toBe("Real research");
});
test("supports a bounded publication date range and publication type", async () => {
  global.fetch = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ message: { items: [work] } }),
  });
  await discover("retrieval", {
    fromYear: "2020",
    untilYear: "2024",
    type: "journal-article",
  });
  const url = new URL(global.fetch.mock.calls[0][0]);
  expect(url.searchParams.get("filter")).toBe(
    "from-pub-date:2020-01-01,until-pub-date:2024-12-31,type:journal-article",
  );
  await expect(
    discover("retrieval", { fromYear: "2025", untilYear: "2020" }),
  ).rejects.toThrow("must not be later");
});
test("rejects malformed upstream data and propagates non-success responses", async () => {
  global.fetch = vi
    .fn()
    .mockResolvedValue({ ok: true, json: async () => ({ message: {} }) });
  await expect(discover("research")).rejects.toThrow("unexpected response");
  global.fetch.mockResolvedValue({ ok: false, status: 500 });
  await expect(discover("research")).rejects.toThrow("500");
});

test("paper discovery stays independent of stale publisher destinations", () => {
  const paper = normalizeWork({
    DOI: "10.1000/old",
    title: ["Deep Learning in Python: Introduction to Deep Learning"],
    URL: "https://publisher.example.test/deleted",
  });
  const search = new URL(paperSearchUrl(paper));
  expect(search.origin).toBe("https://scholar.google.com");
  expect(new URL(paperSearchUrl(paper, "web")).origin).toBe("https://www.google.com");
  expect(search.searchParams.get("q")).toBe('"Deep Learning in Python: Introduction to Deep Learning"');
  expect(paperSourceUrl(paper)).toBe("https://doi.org/10.1000/old");
  expect(citation(paper)).toContain("https://doi.org/10.1000/old");
});
test("encodes DOI punctuation without changing its identifier", () => {
  const link = new URL(doiUrl("10.1000/abc#def?x"));
  expect(link.pathname).toBe("/10.1000/abc%23def%3Fx");
  expect(link.search).toBe("");
  expect(link.hash).toBe("");
  expect(doiUrl("javascript:alert(1)")).toBe("");
  expect(doiUrl("10.1000/with spaces")).toBe("");
  expect(doiUrl("10.1000/abc/../x")).toBe("");
});
test("handles legacy bookmarks and records with missing source links", () => {
  expect(paperSourceUrl({ id: "10.1000/legacy", url: "https://old.example.test" })).toBe("https://doi.org/10.1000/legacy");
  expect(new URL(paperSearchUrl({ title: "Graphs & learning", url: "javascript:alert(1)" })).searchParams.get("q")).toBe('"Graphs & learning"');
  expect(paperSourceUrl({ url: "javascript:alert(1)" })).toBe("");
  expect(paperSearchUrl({ title: "Untitled work" })).toBe("");
  expect(new URL(paperSearchUrl({ title: "Untitled work", doi: "10.1000/id" })).searchParams.get("q")).toBe("10.1000/id");
});
