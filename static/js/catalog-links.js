/** Prefer French Wikipedia (article about the place); keep Wikidata as secondary. */
export function articleLinksHtml(s) {
  const parts = [];
  if (s.wikipedia_fr_url) {
    parts.push(
      `<a class="card-link" href="${s.wikipedia_fr_url}" target="_blank" rel="noopener noreferrer">Wikipédia ↗</a>`
    );
  }
  if (s.wikidata_id) {
    parts.push(
      `<a class="card-link card-link-wikidata" href="https://www.wikidata.org/wiki/${s.wikidata_id}" target="_blank" rel="noopener noreferrer">Wikidata</a>`
    );
  }
  return parts.length ? `<p class="card-external-links">${parts.join(" · ")}</p>` : "";
}
