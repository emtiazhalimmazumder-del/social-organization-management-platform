/* Constants and small renderers shared by the Learning Hub pages. */
const SUBJECTS = ["Mathematics", "English", "Bangla", "Science", "ICT", "Social Studies", "General"];
const LEVELS = [["primary", "Primary"], ["secondary", "Secondary"], ["higher_secondary", "Higher secondary"], ["general", "All levels"]];
const KINDS = [["seminar", "Seminar"], ["competition", "Competition"]];
const REQUEST_COLOR = { requested: "amber", handed_over: "green", cancelled: "gray" };

const percentColor = (p) => (p >= 70 ? "green" : p >= 40 ? "amber" : "red");

function materialCard(m, canAct) {
  const action = m.kind === "digital"
    ? `<a class="btn-primary btn-sm" href="${esc(m.url)}" target="_blank" rel="noopener noreferrer">Open</a>`
    : m.my_request
      ? `<span class="text-sm text-emerald-800">Copy reserved for you. Collect it from the office.</span>
         <button class="btn-outline btn-sm" data-cancel-request="${m.id}">Cancel</button>`
      : m.copies_available > 0
        ? `<button class="btn-primary btn-sm" data-request="${m.id}">Request a copy</button>`
        : '<span class="muted">No copies left</span>';
  return `
    <div class="card flex flex-col">
      <div class="flex items-start justify-between gap-2">
        <h3 class="font-semibold">${esc(m.title)}</h3>
        ${badge(m.kind, m.kind === "digital" ? "blue" : "amber")}
      </div>
      <p class="muted mt-1">${esc(m.subject)} · ${esc(label((LEVELS.find((l) => l[0] === m.level) || [0, m.level])[1]))}</p>
      <p class="mt-2 flex-1 text-sm">${esc(m.description)}</p>
      ${m.topics ? `<p class="muted mt-2">Topics: ${esc(m.topics)}</p>` : ""}
      ${m.kind === "physical" ? `<p class="muted mt-1">${m.copies_available} of ${m.copies_total} copies available</p>` : ""}
      <div class="mt-3 flex flex-wrap items-center gap-2">${canAct ? action : '<span class="muted">Log in to request a copy</span>'}</div>
    </div>`;
}

function eventSummary(e) {
  const when = formatDate(e.starts_at);
  const spots = e.spots_left === null ? "Open to all" : e.spots_left > 0 ? `${e.spots_left} spots left` : "Full";
  return `<div class="flex flex-wrap items-center gap-2">${badge(e.kind, e.kind === "competition" ? "amber" : "blue")}
      ${e.status === "cancelled" ? badge("cancelled", "red") : ""}</div>
    <p class="muted mt-1">${esc(when)} · ${esc(e.venue)}</p>
    <p class="muted">${e.registered_count} registered · ${esc(spots)}</p>`;
}
