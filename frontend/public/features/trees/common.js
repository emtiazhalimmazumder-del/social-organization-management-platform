/* Constants and small renderers shared by the Tree Plantation pages. */
const TREE_STATUS = [["alive", "Alive and healthy"], ["needs_care", "Needs care"], ["dead", "Did not survive"]];
const TREE_COLOR = { alive: "green", needs_care: "amber", dead: "red" };
const SPECIES = ["Mango", "Jackfruit", "Neem", "Mahogany", "Banyan", "Krishnachura", "Guava", "Coconut", "Teak", "Bamboo", "Litchi", "Raintree",
  "Sonalu", "Tamarind", "Arjun", "Amloki", "Mangrove (Sundari)", "Hijal", "Karoi"];

function progressBar(percent) {
  const width = Math.min(Math.max(Number(percent) || 0, 0), 100);
  return `<div class="h-3 w-full overflow-hidden rounded-full bg-gray-200" role="progressbar" aria-valuenow="${width}" aria-valuemin="0" aria-valuemax="100">
    <div class="h-full rounded-full bg-emerald-600" style="width:${width}%"></div></div>`;
}

function campaignSummary(c) {
  const when = c.end_date ? `${c.start_date} to ${c.end_date}` : `from ${c.start_date}`;
  return `
    <div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(c.title)}</h3>${badge(c.is_open ? "open" : "closed", c.is_open ? "green" : "gray")}</div>
    <p class="muted mt-1">${esc(c.location || "Various places")} · ${esc(when)}</p>
    <p class="mt-2 text-sm">${esc(c.description)}</p>
    <div class="mt-3">${progressBar(c.percent)}</div>
    <div class="mt-2 flex flex-wrap justify-between gap-2 text-sm">
      <span><b>${c.planted_trees.toLocaleString("en-US")}</b> of ${c.target_trees.toLocaleString("en-US")} trees (${c.percent}%)</span>
      <span class="muted">${c.planters} planter(s)${c.alive_percent === null ? "" : " · " + c.alive_percent + "% alive"}</span></div>`;
}

/** Shrinks a phone photo before it is uploaded. Falls back to the original file if the browser cannot do it. */
async function shrinkPhoto(file, maxSide = 1600) {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
    return blob && blob.size < file.size ? new File([blob], "photo.jpg", { type: "image/jpeg" }) : file;
  } catch {
    return file;
  }
}
