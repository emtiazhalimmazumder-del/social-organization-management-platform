/* Constants and small helpers shared by the essentials pages. */
const OFFER_COLOR = { pledged: "amber", received: "green", cancelled: "gray" };
const NEED_COLOR = { pending: "amber", fulfilled: "green", rejected: "red", cancelled: "gray" };
const CATEGORY_NAMES = { clothes: "Clothes", blankets: "Blankets", shoes: "Shoes", hygiene: "Hygiene", other: "Other" };

function groupedOptions(types) {
  const groups = {};
  types.forEach((t) => (groups[t.category] = groups[t.category] || []).push(t));
  return Object.entries(groups).map(([category, items]) =>
    `<optgroup label="${esc(CATEGORY_NAMES[category] || label(category))}">${items.map((t) =>
      `<option value="${t.id}">${esc(t.name)}</option>`).join("")}</optgroup>`).join("");
}

/**
 * A list of "item, condition, quantity" rows that the user can add to and remove from.
 * `hint(row)` may return a small line of text shown under each row (for example how many are in stock).
 */
function itemBuilder(container, types, { condition = true, hint, max = 500 } = {}) {
  const options = groupedOptions(types);

  function addRow(values = {}) {
    const row = document.createElement("div");
    row.className = "grid grid-cols-12 items-start gap-2";
    row.innerHTML = `
      <select class="input col-span-12 sm:col-span-5" data-field="item_type_id" aria-label="Item">${options}</select>
      ${condition ? `<select class="input col-span-6 sm:col-span-3" data-field="condition" aria-label="Condition">
        <option value="used">Used</option><option value="new">New</option></select>` : ""}
      <input class="input ${condition ? "col-span-4 sm:col-span-3" : "col-span-10 sm:col-span-6"}" data-field="quantity"
        type="number" min="1" max="${max}" value="${values.quantity || 1}" aria-label="Quantity" />
      <button type="button" class="btn-outline btn-sm col-span-2 sm:col-span-1" data-remove aria-label="Remove this item">×</button>
      ${hint ? '<p class="muted col-span-12" data-hint></p>' : ""}`;
    if (values.item_type_id) row.querySelector('[data-field="item_type_id"]').value = String(values.item_type_id);
    if (values.condition && condition) row.querySelector('[data-field="condition"]').value = values.condition;
    container.appendChild(row);
    refresh();
  }

  function read() {
    return [...container.children].map((row) => {
      const item = { item_type_id: Number(row.querySelector('[data-field="item_type_id"]').value),
                     quantity: Number(row.querySelector('[data-field="quantity"]').value) };
      if (condition) item.condition = row.querySelector('[data-field="condition"]').value;
      return item;
    });
  }

  function refresh() {
    if (!hint) return;
    [...container.children].forEach((row, i) => {
      row.querySelector("[data-hint]").textContent = hint(read()[i]);
    });
  }

  container.addEventListener("click", (event) => {
    if (event.target.closest("[data-remove]") && container.children.length > 1) {
      event.target.closest(".grid").remove();
      refresh();
    }
  });
  container.addEventListener("change", refresh);
  container.addEventListener("input", refresh);

  function set(rows) {
    container.innerHTML = "";
    (rows && rows.length ? rows : [{}]).forEach(addRow);
  }
  set([]);
  return { add: () => addRow(), read, set, refresh };
}
