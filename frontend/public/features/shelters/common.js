/* Constants and small renderers shared by the shelter pages. */
const DISASTERS = ["flood", "cyclone", "earthquake", "fire", "landslide", "other"];
const HELP_TYPES = ["rescue", "medical", "food", "water", "shelter", "other"];
const REQUEST_COLOR = { pending: "amber", assigned: "blue", resolved: "green", cancelled: "gray" };
const SEVERITY_COLOR = { low: "blue", medium: "amber", high: "red" };
const SEVERITY_BOX = {
  low: "border-sky-300 bg-sky-50",
  medium: "border-amber-300 bg-amber-50",
  high: "border-red-300 bg-red-50",
};

function alertCard(alert, extra = "") {
  return `
    <div class="rounded-xl border p-4 ${SEVERITY_BOX[alert.severity]}">
      <p class="font-semibold">${esc(alert.title)} ${badge(alert.severity, SEVERITY_COLOR[alert.severity])}</p>
      <p class="mt-1 text-sm">${esc(alert.message)}</p>
      <p class="muted mt-1">${esc(label(alert.disaster_type))} · ${esc(alert.district || "Whole country")} · ${esc(formatDate(alert.created_at))}</p>
      ${extra}
    </div>`;
}

function assistanceSummary(r) {
  return `
    <p class="font-semibold">${esc(label(r.assistance_type))} for ${r.people_count} ${badge(r.status, REQUEST_COLOR[r.status])}</p>
    <p class="muted">${esc(formatDate(r.created_at))}</p>
    ${r.description ? `<p class="mt-1 text-sm">${esc(r.description)}</p>` : ""}
    <p class="mt-1 text-sm">${r.shelter
      ? `Assigned shelter: <b>${esc(r.shelter.name)}</b> (${r.shelter.distance_km} km),
         <a class="link" href="tel:${esc(r.shelter.contact_phone)}">${esc(r.shelter.contact_phone)}</a>,
         <a class="link" target="_blank" rel="noopener" href="${directionsLink(r.shelter.latitude, r.shelter.longitude)}">directions</a>`
      : "No shelter assigned yet."}</p>
    ${r.response_note ? `<p class="mt-1 text-sm text-emerald-800">Response: ${esc(r.response_note)}</p>` : ""}`;
}
