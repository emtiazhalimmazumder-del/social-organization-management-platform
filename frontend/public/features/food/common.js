/* Constants and small renderers shared by the food rescue pages. */
const FOOD_TYPES = [["cooked_meal", "Cooked meals"], ["bakery", "Bakery items"], ["packaged", "Packaged food"],
                    ["fruits_vegetables", "Fruits and vegetables"], ["drinks", "Drinks"], ["other", "Other"]];
const STATE_COLOR = { available: "green", claimed: "amber", expired: "gray", cancelled: "gray" };
const PICKUP_COLOR = { requested: "amber", accepted: "blue", declined: "red", picked_up: "blue", delivered: "green", failed: "red", cancelled: "gray" };
const foodTypeName = (code) => (FOOD_TYPES.find((t) => t[0] === code) || [code, label(code)])[1];

function timeLeft(minutes) {
  if (minutes === null || minutes === undefined) return "";
  if (minutes <= 0) return "expired";
  const hours = Math.floor(minutes / 60);
  if (hours >= 48) return `${Math.floor(hours / 24)} days left`;
  return hours ? `${hours} h ${minutes % 60} min left` : `${minutes} min left`;
}

/** Value for a <input type="datetime-local"> in the visitor's own time zone. */
function localInputValue(date) {
  const shifted = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return shifted.toISOString().slice(0, 16);
}

function portionBar(listing) {
  const width = Math.round((listing.portions_available / listing.portions_total) * 100);
  return `<div class="h-2 overflow-hidden rounded-full bg-gray-200"><div class="h-full rounded-full bg-emerald-600" style="width:${width}%"></div></div>`;
}

function listingCard(l) {
  const r = l.restaurant;
  return `
    <div class="card">
      <div class="flex items-start justify-between gap-2">
        <p class="font-semibold">${esc(l.title)}</p>
        ${badge(l.state, STATE_COLOR[l.state])}
      </div>
      <p class="text-sm">${esc(r.name)} ${r.verified ? badge("verified", "blue") : ""}</p>
      <p class="muted">${esc(r.address)}, ${esc(r.district)}${l.distance_km != null ? ` · <b>${l.distance_km} km away</b>` : ""}</p>
      <p class="mt-2 flex flex-wrap gap-1">${badge(foodTypeName(l.food_type), "gray")}
        ${l.minutes_left !== null ? badge(timeLeft(l.minutes_left), l.minutes_left < 120 ? "amber" : "blue") : ""}
        ${l.my_pickup ? badge("my request: " + l.my_pickup, "green") : ""}</p>
      <div class="mt-3">${portionBar(l)}</div>
      <p class="muted mt-1">${l.portions_available} of ${l.portions_total} portions left</p>
      <button class="btn-outline btn-sm mt-3" data-open="${l.id}">Details</button>
    </div>`;
}

function pickupTimeline(p) {
  const steps = [["Requested", p.created_at], ["Accepted", p.accepted_at], ["Picked up", p.picked_up_at], ["Delivered", p.delivered_at]];
  return `<p class="muted mt-1">${steps.filter((s) => s[1]).map((s) => `${s[0]} ${esc(formatDate(s[1]))}`).join(" → ")}</p>`;
}
