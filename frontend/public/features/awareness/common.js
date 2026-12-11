/* Constants and small renderers shared by the Early Marriage Awareness pages. */
const ARTICLE_CATEGORIES = [["law", "The law"], ["health", "Health"], ["education", "Education"], ["rights", "Rights and safety"],
  ["support", "Supporting others"], ["families", "For families"], ["reporting", "Reporting"]];
const RESOURCE_KINDS = [["emergency", "Emergency"], ["helpline", "Helpline"], ["legal_aid", "Legal aid"], ["child_protection", "Child protection"],
  ["health", "Health"], ["counselling", "Counselling"], ["shelter", "Shelter"], ["local_office", "Local office"], ["other", "Other"]];
const AUDIENCE_OPTIONS = [["young_woman", "A young woman"], ["young_man", "A young man"], ["parent", "A parent or guardian"],
  ["teacher_or_leader", "A teacher or community leader"], ["friend", "A friend of someone at risk"], ["other", "Someone else"]];
const DISCLAIMER = "This is general information, not legal or medical advice.";

const categoryLabel = (code) => (ARTICLE_CATEGORIES.find((c) => c[0] === code) || [code, label(code)])[1];
const kindLabel = (code) => (RESOURCE_KINDS.find((k) => k[0] === code) || [code, label(code)])[1];

function articleCard(a, reason) {
  return `
    <a class="card block hover:border-emerald-600" href="/features/awareness/?article=${a.id}">
      <div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(a.title)}</h3>${badge(categoryLabel(a.category), "blue")}</div>
      <p class="mt-2 text-sm">${esc(a.summary)}</p>
      ${reason ? `<p class="mt-2 rounded-lg bg-emerald-50 p-2 text-sm">${esc(reason)}</p>` : ""}
    </a>`;
}

function resourceCard(r, reason, footer = "") {
  const phone = r.phone ? `<a class="btn-primary btn-sm" href="tel:${esc(r.phone.replace(/[^\d+]/g, ""))}">Call ${esc(r.phone)}</a>` : "";
  const site = r.website ? `<a class="link text-sm" href="${esc(r.website)}" target="_blank" rel="noopener noreferrer">Website</a>` : "";
  const verified = r.is_verified
    ? `<span class="badge bg-emerald-100 text-emerald-800">Checked by our team${r.verified_at ? " on " + esc(formatDate(r.verified_at).split(",").slice(0, 2).join(",")) : ""}</span>`
    : '<span class="badge bg-amber-100 text-amber-800">Not yet checked by our team. Please confirm before relying on it.</span>';
  return `
    <div class="card">
      <div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(r.name)}</h3>${badge(kindLabel(r.kind), r.kind === "emergency" ? "red" : "blue")}</div>
      <p class="mt-1 text-sm">${esc(r.description)}</p>
      <p class="muted mt-1">${esc(r.area)}${r.hours ? " · " + esc(r.hours) : ""}</p>
      ${reason ? `<p class="mt-2 rounded-lg bg-emerald-50 p-2 text-sm">${esc(reason)}</p>` : ""}
      <div class="mt-2">${verified}</div>
      <div class="mt-3 flex flex-wrap items-center gap-3">${phone}${site}</div>
      ${footer}
    </div>`;
}
