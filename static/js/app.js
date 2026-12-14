const $ = (id) => document.getElementById(id);

const MATERIAL_ROWS = [
  { key: "terrace", label: "Hoofdframe", type: "frame", always: true },
  { key: "terrace_top", label: "Dakpaneel", type: "roof", always: true },
  { key: "top_side_pane", label: "Top side pane", type: "top_side", always: true },
  { key: "left_pane", label: "Linkerpaneel", type: "side", element: "left_pane" },
  { key: "right_pane", label: "Rechterpaneel", type: "side", element: "right_pane" },
  {
    key: "front_panel_left",
    label: "Voorpaneel links",
    type: "side",
    element: "front_panel_left",
  },
  {
    key: "front_panel_right",
    label: "Voorpaneel rechts",
    type: "side",
    element: "front_panel_right",
  },
  {
    key: "front_pane_no_pole",
    label: "Voorpaneel zonder palen",
    type: "side",
    element: "front_pane_no_pole",
  },
];

const TOGGLE_KEYS = [
  "backpoles",
  "left_pane",
  "right_pane",
  "front_panel_left",
  "front_panel_right",
  "front_pane_no_pole",
];

// Hard dimension limits in centimetres. Keep in sync with app.py/viewer.js.
const DIMENSION_LIMITS = {
  width: { min: 100, max: 600, label: "Breedte" },
  height: { min: 100, max: 300, label: "Hoogte" },
  depth: { min: 100, max: 400, label: "Diepte" },
};

function clampDimension(key, value) {
  const limit = DIMENSION_LIMITS[key];
  return Math.min(limit.max, Math.max(limit.min, value));
}

function normalizeDimensions(dimensions) {
  return {
    width: clampDimension("width", Number(dimensions?.width) || 306),
    height: clampDimension("height", Number(dimensions?.height) || 200),
    depth: clampDimension("depth", Number(dimensions?.depth) || 206),
  };
}

const moneyFormatter = new Intl.NumberFormat("nl-NL", {
  style: "currency",
  currency: "EUR",
});

const dateFormatter = new Intl.DateTimeFormat("nl-NL", {
  dateStyle: "medium",
  timeStyle: "short",
});

const store = {
  catalog: null,
  settings: { btw_rate: 21, profit_margin: 20 },
  defaults: null,
  config: null,
  client: { name: "", address: "", phone: "", email: "" },
  quotes: [],
  tables: [],
  currentQuoteId: null,
  quoteMode: "new",
  calc: null,
  calcSeq: 0,
  showDetails: false,
  viewer: null,
  viewerReady: false,
  busy: false,
  db: {
    table: null,
    columns: [],
    rows: [],
    selectedId: null,
    mode: "edit",
  },
};

const els = {};

function cacheElements() {
  Object.assign(els, {
    tabs: [...document.querySelectorAll(".tab")],
    panes: [...document.querySelectorAll(".tab-pane")],
    saveStatus: $("save-status"),
    quickSave: $("quick-save"),
    dimWidth: $("dim-width"),
    dimHeight: $("dim-height"),
    dimDepth: $("dim-depth"),
    applyDimensions: $("apply-dimensions"),
    dimensionHint: $("dimension-hint"),
    noPoleHint: $("no-pole-hint"),
    modelPrice: $("model-price"),
    modelPriceIncl: $("model-price-incl"),
    materialsList: $("materials-list"),
    quoteMode: $("quote-mode"),
    quotePickerWrap: $("quote-picker-wrap"),
    quoteSelect: $("quote-select"),
    currentQuote: $("current-quote"),
    currentQuoteLabel: $("current-quote-label"),
    clientName: $("client-name"),
    clientAddress: $("client-address"),
    clientPhone: $("client-phone"),
    clientEmail: $("client-email"),
    accessorySelect: $("accessory-select"),
    addAccessory: $("add-accessory"),
    accessoriesList: $("accessories-list"),
    accessoryCount: $("accessory-count"),
    discount: $("discount"),
    quoteSummary: $("quote-summary"),
    quoteDetails: $("quote-details"),
    toggleDetails: $("toggle-details"),
    saveQuote: $("save-quote"),
    exportWord: $("export-word"),
    exportPdf: $("export-pdf"),
    refreshQuotes: $("refresh-quotes"),
    quotesList: $("quotes-list"),
    settingBtw: $("setting-btw"),
    settingMargin: $("setting-margin"),
    settingFrameBase: $("setting-frame-base"),
    settingFrameM2: $("setting-frame-m2"),
    settingFrameHeight: $("setting-frame-height"),
    settingBackPole: $("setting-back-pole"),
    settingFrontPole: $("setting-front-pole"),
    settingTemplate: $("setting-template"),
    settingSavedir: $("setting-savedir"),
    settingCompanyName: $("setting-company-name"),
    settingCompanyAddress: $("setting-company-address"),
    settingCompanyPhone: $("setting-company-phone"),
    settingCompanyEmail: $("setting-company-email"),
    settingCompanyIban: $("setting-company-iban"),
    settingValidDays: $("setting-valid-days"),
    settingDepositPercentage: $("setting-deposit-percentage"),
    settingDepositDays: $("setting-deposit-days"),
    settingPaymentDays: $("setting-payment-days"),
    settingQuoteNotes: $("setting-quote-notes"),
    saveSettings: $("save-settings"),
    priceEditor: $("price-editor"),
    dbTable: $("db-table"),
    dbRefresh: $("db-refresh"),
    dbRecordWrap: $("db-record-wrap"),
    dbRecord: $("db-record"),
    dbFields: $("db-fields"),
    dbSave: $("db-save"),
    dbDelete: $("db-delete"),
    dbStatus: $("db-status"),
    viewerContainer: $("viewer-container"),
    viewerLoading: $("viewer-loading"),
    viewerFallback: $("viewer-fallback"),
    viewerDimensions: $("viewer-dimensions"),
    viewerReset: $("viewer-reset"),
    toastContainer: $("toast-container"),
  });
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatMoney(value) {
  return moneyFormatter.format(Number(value) || 0);
}

function formatNumber(value, digits = 1) {
  return new Intl.NumberFormat("nl-NL", {
    maximumFractionDigits: digits,
  }).format(Number(value) || 0);
}

function formatDate(value) {
  if (!value) return "";
  const parsed = new Date(String(value).includes("T") ? value : String(value).replace(" ", "T"));
  return Number.isNaN(parsed.getTime()) ? String(value) : dateFormatter.format(parsed);
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function debounce(fn, wait) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

function showToast(message, type = "info", timeout = 4200) {
  const toast = document.createElement("div");
  toast.className = `toast${type === "info" ? "" : ` ${type}`}`;
  toast.textContent = message;
  els.toastContainer.appendChild(toast);
  window.setTimeout(() => {
    toast.classList.add("is-leaving");
    window.setTimeout(() => toast.remove(), 220);
  }, timeout);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : null;
  if (response.status === 401) {
    window.location.href = "/login";
    throw new Error(payload?.error || "Niet ingelogd.");
  }
  if (!response.ok) {
    throw new Error(payload?.error || `Serverfout (${response.status})`);
  }
  return payload;
}

function setSaveStatus(status, label) {
  els.saveStatus.dataset.state = status;
  els.saveStatus.textContent = label;
}

function mergeConfig(defaults, incoming) {
  if (!incoming) return clone(defaults);
  return {
    ...clone(defaults),
    ...clone(incoming),
    dimensions: normalizeDimensions({
      ...clone(defaults.dimensions),
      ...(incoming.dimensions || {}),
    }),
    elements: {
      ...clone(defaults.elements),
      ...(incoming.elements || {}),
    },
    materials: {
      ...clone(defaults.materials),
      ...(incoming.materials || {}),
    },
    accessories: { ...(incoming.accessories || {}) },
    discount: incoming.discount ?? defaults.discount ?? 0,
    show_cost_prices: Boolean(incoming.show_cost_prices),
  };
}

/* ------------------------------------------------------------------ tabs */

function activateTab(name) {
  for (const button of els.tabs) {
    const active = button.dataset.tab === name;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", String(active));
  }
  for (const pane of els.panes) {
    pane.classList.toggle("active", pane.id === `tab-${name}`);
  }

  const adminMode = name === "admin";
  document.body.classList.toggle("admin-mode", adminMode);

  // When leaving/entering admin mode the 3D viewport visibility changes;
  // force a resize so the renderer matches the restored layout.
  requestAnimationFrame(() => window.dispatchEvent(new Event("resize")));
  setTimeout(() => window.dispatchEvent(new Event("resize")), 60);

  if (name === "quotes") {
    renderQuotes();
  }
  if (name === "settings") {
    renderPriceEditor();
  }
  if (name === "admin") {
    loadUsers().catch((error) => showToast(error.message, "error"));
    ensureDbManager().catch((error) => showToast(error.message, "error"));
  }
}

/* --------------------------------------------------------------- bootstrap */

async function loadBootstrap() {
  const data = await api("/api/bootstrap");
  applyBootstrap(data);
  return data;
}

function applyBootstrap(data) {
  store.catalog = data.catalog;
  store.settings = data.settings;
  store.defaults = data.defaults;
  store.quotes = data.quotes || [];
  store.tables = data.tables || [];

  loadSettingsIntoForm();
  populateAccessorySelect();
  populateDbTableSelect();
  renderMaterials();
  renderAccessories();
  renderQuotes();
  renderQuoteSelect();
  syncQuoteModeUI();
}

function loadSettingsIntoForm() {
  els.settingBtw.value = String(store.settings.btw_rate ?? 21);
  els.settingMargin.value = String(store.settings.profit_margin ?? 20);
  els.settingFrameBase.value = String(store.settings.frame_base_cost ?? 280);
  els.settingFrameM2.value = String(store.settings.frame_cost_per_m2 ?? 95);
  els.settingFrameHeight.value = String(store.settings.frame_height_surcharge_per_cm ?? 0.75);
  els.settingBackPole.value = String(store.settings.back_pole_cost_each ?? 65);
  els.settingFrontPole.value = String(store.settings.front_pole_cost_each ?? 55);
  els.settingTemplate.value = store.settings.word_template_path || "";
  els.settingSavedir.value = store.settings.word_save_directory || "";
  els.settingCompanyName.value = store.settings.company_name || "";
  els.settingCompanyAddress.value = store.settings.company_address || "";
  els.settingCompanyPhone.value = store.settings.company_phone || "";
  els.settingCompanyEmail.value = store.settings.company_email || "";
  els.settingCompanyIban.value = store.settings.company_iban || "";
  els.settingValidDays.value = String(store.settings.quote_valid_days ?? 30);
  els.settingDepositPercentage.value = String(store.settings.deposit_percentage ?? 40);
  els.settingDepositDays.value = String(store.settings.deposit_days ?? 14);
  els.settingPaymentDays.value = String(store.settings.payment_days ?? 14);
  els.settingQuoteNotes.value = store.settings.quote_notes || "";
  renderPriceEditor();
}

/* ---------------------------------------------------------------- config */

function applyConfigToForm() {
  const dimensions = store.config.dimensions;
  els.dimWidth.value = String(Math.round(dimensions.width * 100) / 100);
  els.dimHeight.value = String(Math.round(dimensions.height * 100) / 100);
  els.dimDepth.value = String(Math.round(dimensions.depth * 100) / 100);

  els.clientName.value = store.client.name || "";
  els.clientAddress.value = store.client.address || "";
  els.clientPhone.value = store.client.phone || "";
  els.clientEmail.value = store.client.email || "";

  els.discount.value = String(store.config.discount || 0);
  syncToggleInputs();
  syncQuoteModeUI();
  updateViewerBadge();
}

function syncClientFromForm() {
  store.client = {
    name: els.clientName.value.trim(),
    address: els.clientAddress.value.trim(),
    phone: els.clientPhone.value.trim(),
    email: els.clientEmail.value.trim(),
  };
}

function syncToggleInputs() {
  for (const key of TOGGLE_KEYS) {
    const input = $(`toggle-${key}`);
    if (input) input.checked = Boolean(store.config.elements[key]);
  }
  const width = Number(store.config.dimensions.width) || 0;
  const noPoleInput = $("toggle-front_pane_no_pole");
  const noPoleRow = $("row-front_pane_no_pole");
  const disabled = width >= 400;
  if (noPoleInput) noPoleInput.disabled = disabled;
  if (noPoleRow) noPoleRow.classList.toggle("is-disabled", disabled);
  els.noPoleHint.hidden = !disabled;
}

function updateViewerBadge() {
  const dimensions = store.config.dimensions;
  els.viewerDimensions.textContent =
    `${formatNumber(dimensions.width, 0)} × ${formatNumber(dimensions.height, 0)} × ` +
    `${formatNumber(dimensions.depth, 0)} cm`;
}

function updateViewer() {
  if (store.viewerReady && store.viewer) {
    store.viewer.setState(store.config);
  }
}

function touch() {
  setSaveStatus("dirty", "Niet-opgeslagen wijzigingen");
  saveDraft();
  scheduleCalc();
}

function applyDimensions() {
  const inputFor = {
    width: els.dimWidth,
    height: els.dimHeight,
    depth: els.dimDepth,
  };
  const raw = {
    width: Number(els.dimWidth.value),
    height: Number(els.dimHeight.value),
    depth: Number(els.dimDepth.value),
  };

  for (const key of Object.keys(raw)) {
    if (!Number.isFinite(raw[key])) {
      showToast(`${DIMENSION_LIMITS[key].label} moet een getal zijn.`, "error");
      inputFor[key].focus();
      return;
    }
  }

  const dimensions = {};
  const adjusted = [];
  for (const key of Object.keys(raw)) {
    const limit = DIMENSION_LIMITS[key];
    dimensions[key] = clampDimension(key, raw[key]);
    if (dimensions[key] !== raw[key]) {
      adjusted.push(
        `${limit.label.toLowerCase()} ${limit.min}–${limit.max} cm`
      );
    }
  }

  els.dimWidth.value = String(dimensions.width);
  els.dimHeight.value = String(dimensions.height);
  els.dimDepth.value = String(dimensions.depth);

  store.config.dimensions = dimensions;
  if (adjusted.length) {
    showToast(`Afmeting begrensd: ${adjusted.join(", ")}.`, "info");
  }
  if (dimensions.width >= 400) {
    store.config.elements.front_pane_no_pole = false;
  }
  syncToggleInputs();
  updateViewer();
  updateViewerBadge();
  setSaveStatus("dirty", "Niet-opgeslagen wijzigingen");
  saveDraft();
  recalc();
}

function handleToggle(key, checked) {
  if (!(key in store.config.elements)) return;

  store.config.elements[key] = checked;
  if (key === "front_pane_no_pole" && checked) {
    store.config.elements.front_panel_left = false;
    store.config.elements.front_panel_right = false;
  }
  if (
    (key === "front_panel_left" || key === "front_panel_right") &&
    checked
  ) {
    store.config.elements.front_pane_no_pole = false;
  }

  syncToggleInputs();
  syncMaterialVisibility();
  updateViewer();
  touch();
}

/* -------------------------------------------------------------- materials */

function catalogPool(kind) {
  if (!store.catalog) return [];
  if (kind === "frame") return store.catalog.frame_colors;
  if (kind === "roof") return store.catalog.roof_panes;
  if (kind === "side") return store.catalog.side_panes;
  if (kind === "frame_solid") return store.catalog.top_side_panes;
  return [];
}

function materialOptions(type) {
  if (!store.catalog) return [];
  if (type === "frame") return store.catalog.frame_colors;
  if (type === "roof") return store.catalog.roof_panes;
  if (type === "side") return store.catalog.side_panes;
  if (type === "top_side") return store.catalog.top_side_panes;
  return [];
}

function findMaterialByValue(value) {
  if (!value) return null;
  const separator = value.indexOf(":");
  const kind = value.slice(0, separator);
  const materialId = Number(value.slice(separator + 1));
  return (
    catalogPool(kind).find(
      (item) => item.kind === kind && Number(item.id) === materialId
    ) || null
  );
}

function materialForRow(key) {
  return (
    store.config?.materials?.[key] ||
    store.defaults?.materials?.[key] || {
      kind: "frame",
      id: null,
      name: "Geen",
      hex: "#383E42",
    }
  );
}

function renderMaterials() {
  if (!store.catalog || !store.config) return;
  els.materialsList.innerHTML = MATERIAL_ROWS.map((row) => {
    const current = materialForRow(row.key);
    const options = materialOptions(row.type);
    const optionsHtml = options
      .map((item) => {
        const value = `${item.kind}:${item.id}`;
        const selected =
          item.kind === current.kind && Number(item.id) === Number(current.id);
        return `<option value="${escapeHtml(value)}"${selected ? " selected" : ""}>${escapeHtml(item.label)}</option>`;
      })
      .join("");

    return `
      <div class="material-row" data-row="${escapeHtml(row.key)}">
        <span class="material-label">
          <span class="swatch" style="background:${escapeHtml(current.hex || "#383E42")}"></span>
          ${escapeHtml(row.label)}
        </span>
        <select data-material-key="${escapeHtml(row.key)}" aria-label="${escapeHtml(row.label)}">${optionsHtml}</select>
      </div>`;
  }).join("");

  syncMaterialVisibility();
}

function syncMaterialValues() {
  for (const row of MATERIAL_ROWS) {
    const wrapper = els.materialsList.querySelector(`[data-row="${row.key}"]`);
    if (!wrapper) continue;
    const select = wrapper.querySelector("select");
    const swatch = wrapper.querySelector(".swatch");
    const current = materialForRow(row.key);
    const value = `${current.kind}:${current.id}`;
    if (select && [...select.options].some((option) => option.value === value)) {
      select.value = value;
    }
    if (swatch) swatch.style.background = current.hex || "#383E42";
  }
  syncMaterialVisibility();
}

function syncMaterialVisibility() {
  if (!store.config) return;
  const width = Number(store.config.dimensions.width) || 0;
  for (const row of MATERIAL_ROWS) {
    const wrapper = els.materialsList.querySelector(`[data-row="${row.key}"]`);
    if (!wrapper) continue;
    let visible = true;
    if (row.element) visible = Boolean(store.config.elements[row.element]);
    if (row.key === "front_pane_no_pole" && width >= 400) visible = false;
    wrapper.classList.toggle("is-hidden", !visible);
  }
}

function handleMaterialChange(select) {
  const key = select.dataset.materialKey;
  const material = findMaterialByValue(select.value);
  if (!key || !material) return;

  store.config.materials[key] = clone(material);
  if (key === "terrace") {
    store.config.materials.backpoles = clone(material);
    store.config.materials.front_pole_mid = clone(material);
  }
  syncMaterialValues();
  updateViewer();
  touch();
}

/* ------------------------------------------------------------- accessories */

function populateAccessorySelect() {
  if (!store.catalog) return;
  const options = store.catalog.accessories
    .map(
      (item) =>
        `<option value="${item.id}">${escapeHtml(item.name)} — ${formatMoney(
          (Number(item.cost_price) || 0) *
            (1 + (Number(store.settings.profit_margin) || 0) / 100)
        )}</option>`
    )
    .join("");
  els.accessorySelect.innerHTML =
    options || '<option value="">Geen accessoires beschikbaar</option>';
}

function accessoryUnitPrice(item) {
  if (!item) return 0;
  const base = Number(item.cost_price ?? item.price ?? 0);
  return base * (1 + (Number(store.settings.profit_margin) || 0) / 100);
}

function renderAccessories() {
  if (!store.config || !store.catalog) return;
  const entries = Object.entries(store.config.accessories || {})
    .map(([id, quantity]) => ({
      id,
      quantity: Number(quantity) || 0,
      item: store.catalog.accessories.find((entry) => String(entry.id) === String(id)),
    }))
    .filter((entry) => entry.item && entry.quantity > 0)
    .sort((a, b) => Number(a.id) - Number(b.id));

  const totalQuantity = entries.reduce((sum, entry) => sum + entry.quantity, 0);
  els.accessoryCount.textContent = `${totalQuantity} geselecteerd`;

  if (!entries.length) {
    els.accessoriesList.innerHTML =
      '<div class="accessory-empty">Nog geen accessoires toegevoegd.</div>';
    return;
  }

  els.accessoriesList.innerHTML = entries
    .map(
      ({ id, quantity, item }) => `
        <div class="accessory-item" data-accessory-id="${escapeHtml(id)}">
          <div class="accessory-info">
            <strong>${escapeHtml(item.name)}</strong>
            <small>${formatMoney(accessoryUnitPrice(item))} / ${escapeHtml(item.unit || "stuk")}</small>
          </div>
          <div class="qty-control">
            <button type="button" data-accessory-action="dec" aria-label="Aantal verlagen">−</button>
            <span>${quantity}</span>
            <button type="button" data-accessory-action="inc" aria-label="Aantal verhogen">+</button>
          </div>
          <button type="button" class="accessory-remove" data-accessory-action="remove" aria-label="Accessoire verwijderen">×</button>
        </div>`
    )
    .join("");
}

function changeAccessory(id, delta) {
  const key = String(id);
  const current = Number(store.config.accessories[key] || 0);
  const next = current + delta;
  if (next <= 0) {
    delete store.config.accessories[key];
  } else {
    store.config.accessories[key] = next;
  }
  renderAccessories();
  touch();
}

function removeAccessory(id) {
  delete store.config.accessories[String(id)];
  renderAccessories();
  touch();
}

function handleAccessoryListClick(event) {
  const button = event.target.closest("[data-accessory-action]");
  if (!button) return;
  const container = button.closest("[data-accessory-id]");
  if (!container) return;
  const id = container.dataset.accessoryId;
  const action = button.dataset.accessoryAction;
  if (action === "inc") changeAccessory(id, 1);
  if (action === "dec") changeAccessory(id, -1);
  if (action === "remove") removeAccessory(id);
}

/* ------------------------------------------------------------ calculation */

const scheduleCalc = debounce(() => recalc(), 180);

async function recalc() {
  if (!store.config) return;
  const signature = JSON.stringify(store.config);
  const sequence = ++store.calcSeq;

  try {
    const data = await api("/api/quote/calculate", {
      method: "POST",
      body: JSON.stringify({ config: store.config }),
    });
    if (sequence !== store.calcSeq) return;
    if (signature !== JSON.stringify(store.config)) return;

    store.config = data.config;
    store.calc = data.calculation;

    syncToggleInputs();
    syncMaterialValues();
    updateViewer();
    updateViewerBadge();
    renderSummary();
    updateModelPrice();
  } catch (error) {
    showToast(error.message, "error");
  }
}

function renderSummary() {
  const calc = store.calc;
  if (!calc) {
    els.quoteSummary.innerHTML =
      '<p class="hint">Prijs wordt berekend…</p>';
    return;
  }

  const lines = [
    ["Subtotaal excl. btw", calc.subtotal_excl_btw, ""],
  ];
  if (calc.discount > 0) {
    lines.push(["Korting", -calc.discount, "discount"]);
    lines.push(["Totaal excl. btw", calc.total_excl_btw, ""]);
  }
  lines.push([`BTW (${formatNumber(calc.btw_rate, 1)}%)`, calc.btw_amount, ""]);
  lines.push(["Totaal incl. btw", calc.total_incl_btw, "total"]);

  els.quoteSummary.innerHTML = lines
    .map(
      ([label, value, className]) => `
        <div class="summary-line ${className}">
          <span>${escapeHtml(label)}</span>
          <strong>${formatMoney(value)}</strong>
        </div>`
    )
    .join("");

  const detailRows = calc.items
    .map(
      (item) => `
        <div class="detail-row" title="Kostprijs ${formatMoney(item.cost)}">
          <span>${escapeHtml(item.label)}</span>
          <span>${formatMoney(item.sell)}</span>
        </div>`
    )
    .join("");
  const footer = `
    <div class="detail-row detail-total">
      <span>Totale kostprijs</span>
      <span>${formatMoney(calc.total_cost)}</span>
    </div>
    <div class="detail-row">
      <span>Winstmarge</span>
      <span>${formatNumber(calc.profit_percentage, 1)}%</span>
    </div>`;

  els.quoteDetails.innerHTML = detailRows + footer;
  els.quoteDetails.hidden = !store.showDetails;
  els.toggleDetails.textContent = store.showDetails ? "Verberg" : "Details";
}

function updateModelPrice() {
  if (!store.calc) {
    els.modelPrice.textContent = "—";
    els.modelPriceIncl.textContent = "—";
    return;
  }
  els.modelPrice.textContent = formatMoney(store.calc.total_excl_btw);
  els.modelPriceIncl.textContent = formatMoney(store.calc.total_incl_btw);
}

/* ----------------------------------------------------------------- quotes */

function quoteDisplayName(quote) {
  return quote.client_name || "Zonder naam";
}

function renderQuotes() {
  if (!store.quotes.length) {
    els.quotesList.innerHTML = `
      <div class="empty-state">
        <strong>Nog geen opgeslagen offertes</strong>
        Stel een terras samen en sla de eerste offerte op.
      </div>`;
    return;
  }

  els.quotesList.innerHTML = store.quotes
    .map((quote) => {
      const totalIncl =
        (Number(quote.total_excl_btw) || 0) + (Number(quote.btw) || 0);
      const isCurrent = Number(quote.id) === Number(store.currentQuoteId);
      return `
        <article class="quote-card${isCurrent ? " is-current" : ""}" data-quote-id="${quote.id}">
          <div class="quote-card-head">
            <strong>${escapeHtml(quoteDisplayName(quote))}</strong>
            <span>${formatMoney(totalIncl)}</span>
          </div>
          <div class="quote-meta">
            <span>#${quote.id}</span>
            <span>${formatNumber(quote.width, 0)} × ${formatNumber(quote.depth, 0)} cm</span>
            <span>${escapeHtml(quote.frame_type || "—")}</span>
            <span>${escapeHtml(formatDate(quote.created_at))}</span>
            ${quote.discount ? `<span>Korting ${formatMoney(quote.discount)}</span>` : ""}
          </div>
          <div class="quote-card-actions">
            <button type="button" class="btn btn-sm btn-secondary" data-quote-action="load">Laden</button>
            <button type="button" class="btn btn-sm btn-danger" data-quote-action="delete">Verwijderen</button>
          </div>
        </article>`;
    })
    .join("");
}

function renderQuoteSelect() {
  if (!store.quotes.length) {
    els.quoteSelect.innerHTML = '<option value="">Geen offertes</option>';
    els.quoteSelect.disabled = true;
    return;
  }
  els.quoteSelect.disabled = false;
  els.quoteSelect.innerHTML = store.quotes
    .map((quote) => {
      const totalIncl =
        (Number(quote.total_excl_btw) || 0) + (Number(quote.btw) || 0);
      return `<option value="${quote.id}">#${quote.id} — ${escapeHtml(
        quoteDisplayName(quote)
      )} (${formatMoney(totalIncl)})</option>`;
    })
    .join("");

  if (
    store.currentQuoteId &&
    [...els.quoteSelect.options].some(
      (option) => Number(option.value) === Number(store.currentQuoteId)
    )
  ) {
    els.quoteSelect.value = String(store.currentQuoteId);
  }
}

function syncQuoteModeUI() {
  els.quoteMode.value = store.quoteMode;
  els.quotePickerWrap.hidden = store.quoteMode !== "old";
  els.currentQuote.hidden = !store.currentQuoteId;

  if (store.currentQuoteId) {
    const quote = store.quotes.find(
      (entry) => Number(entry.id) === Number(store.currentQuoteId)
    );
    els.currentQuoteLabel.textContent = `Offerte #${store.currentQuoteId}${
      quote ? ` · ${quoteDisplayName(quote)}` : ""
    }`;
  }

  els.saveQuote.textContent = store.currentQuoteId
    ? "Wijzigingen opslaan"
    : "Offerte opslaan";

  if (store.currentQuoteId) {
    els.quoteSelect.value = String(store.currentQuoteId);
  }
}

async function refreshQuotes() {
  const data = await api("/api/quotes");
  store.quotes = data.quotes || [];
  renderQuotes();
  renderQuoteSelect();
  syncQuoteModeUI();
}

async function loadQuote(quoteId, options = {}) {
  const data = await api(`/api/quotes/${quoteId}`);
  const quote = data.quote;

  store.config = data.config;
  store.client = {
    name: quote.client_name || "",
    address: quote.address || "",
    phone: quote.phone_number || "",
    email: quote.email || "",
  };
  store.currentQuoteId = quote.id;
  store.quoteMode = "old";
  store.showDetails = false;

  applyConfigToForm();
  renderMaterials();
  renderAccessories();
  renderQuoteSelect();
  syncQuoteModeUI();
  updateViewer();
  await recalc();
  setSaveStatus("saved", `Offerte #${quote.id} geladen`);
  if (!options.skipDraft) saveDraft();

  if (!options.silent) {
    showToast(`Offerte #${quote.id} geladen.`);
  }
  return true;
}

function resetToNewQuote(options = {}) {
  store.currentQuoteId = null;
  store.quoteMode = "new";
  if (options.clearClient) {
    store.client = { name: "", address: "", phone: "", email: "" };
  }

  // The left panel is off by default and must not be carried over from a
  // loaded quote when the user starts a new one.
  store.config.elements.left_pane = false;

  applyConfigToForm();
  renderMaterials();
  updateViewer();
  renderQuoteSelect();
  syncQuoteModeUI();
  setSaveStatus("draft", "Concept");
  saveDraft();
}

async function handleQuoteModeChange() {
  const mode = els.quoteMode.value;
  if (mode === "old") {
    if (!store.quotes.length) {
      showToast("Er zijn nog geen opgeslagen offertes.", "warn");
      els.quoteMode.value = "new";
      return;
    }
    try {
      const quoteId = store.currentQuoteId || store.quotes[0].id;
      await loadQuote(quoteId);
    } catch (error) {
      showToast(error.message, "error");
    }
    return;
  }
  resetToNewQuote({ clearClient: true });
}

async function handleQuoteSelectChange() {
  const quoteId = Number(els.quoteSelect.value);
  if (!quoteId || quoteId === store.currentQuoteId) return;
  try {
    await loadQuote(quoteId);
  } catch (error) {
    showToast(error.message, "error");
  }
}

function handleQuotesListClick(event) {
  const button = event.target.closest("[data-quote-action]");
  if (!button) return;
  const card = button.closest("[data-quote-id]");
  if (!card) return;
  const quoteId = Number(card.dataset.quoteId);

  if (button.dataset.quoteAction === "load") {
    loadQuote(quoteId)
      .then(() => activateTab("offerte"))
      .catch((error) => showToast(error.message, "error"));
    return;
  }

  if (button.dataset.quoteAction === "delete") {
    const quote = store.quotes.find((entry) => Number(entry.id) === quoteId);
    const name = quote ? quoteDisplayName(quote) : `#${quoteId}`;
    if (!window.confirm(`Offerte ${name} verwijderen?`)) return;
    api(`/api/quotes/${quoteId}`, { method: "DELETE" })
      .then(async () => {
        if (Number(store.currentQuoteId) === quoteId) {
          resetToNewQuote({ clearClient: false });
        }
        await refreshQuotes();
        showToast(`Offerte #${quoteId} verwijderd.`);
      })
      .catch((error) => showToast(error.message, "error"));
  }
}

/* ------------------------------------------------------------- save/export */

function captureImage() {
  if (!store.viewerReady || !store.viewer) return null;
  try {
    return store.viewer.capture();
  } catch (error) {
    console.warn("Could not capture 3D view", error);
    return null;
  }
}

function setBusy(button, busy, label) {
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    button.textContent = label;
    button.disabled = true;
  } else {
    if (button.dataset.label) button.textContent = button.dataset.label;
    button.disabled = false;
  }
}

async function handleSave() {
  if (store.busy) return;
  syncClientFromForm();
  if (!store.client.name) {
    showToast("Vul een klantnaam in voordat je de offerte opslaat.", "error");
    els.clientName.focus();
    activateTab("offerte");
    return;
  }

  store.busy = true;
  setBusy(els.saveQuote, true, "Opslaan…");
  setBusy(els.quickSave, true, "Opslaan…");

  try {
    const imageData = captureImage();
    const isUpdate = Boolean(store.currentQuoteId) && store.quoteMode === "old";
    const data = await api(
      isUpdate ? `/api/quotes/${store.currentQuoteId}` : "/api/quotes",
      {
        method: isUpdate ? "PUT" : "POST",
        body: JSON.stringify({
          client: store.client,
          config: store.config,
          image_data: imageData,
        }),
      }
    );

    store.currentQuoteId = data.id;
    store.quoteMode = "old";
    store.config = data.config;
    store.calc = data.calculation;

    syncToggleInputs();
    syncMaterialValues();
    updateViewer();
    updateViewerBadge();
    renderSummary();
    updateModelPrice();
    await refreshQuotes();
    syncQuoteModeUI();
    setSaveStatus("saved", `Offerte #${data.id} opgeslagen`);
    saveDraft();
    showToast(`Offerte #${data.id} opgeslagen.`);
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    store.busy = false;
    setBusy(els.saveQuote, false);
    setBusy(els.quickSave, false);
    syncQuoteModeUI();
  }
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function filenameFromDisposition(header, fallback) {
  if (!header) return fallback;
  const match = /filename\*?=(?:UTF-8''|")?([^";]+)/i.exec(header);
  if (!match) return fallback;
  try {
    return decodeURIComponent(match[1].trim());
  } catch {
    return match[1].trim();
  }
}

async function handleExport(format) {
  syncClientFromForm();
  const button = format === "docx" ? els.exportWord : els.exportPdf;
  setBusy(button, true, "Genereren…");

  try {
    const response = await fetch(`/api/export/${format}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        client: {
          ...store.client,
          name: store.client.name || "Client",
        },
        config: store.config,
        quote_id: store.currentQuoteId,
        filename: store.client.name || "Client",
      }),
    });

    if (!response.ok) {
      let message = `Export mislukt (${response.status}).`;
      try {
        const payload = await response.json();
        if (payload?.error) message = payload.error;
      } catch {
        // Ignore non-JSON error bodies.
      }
      throw new Error(message);
    }

    const blob = await response.blob();
    const fallback = `Offerte_${(store.client.name || "Client").replaceAll(" ", "_")}.${format}`;
    const filename = filenameFromDisposition(
      response.headers.get("content-disposition"),
      fallback
    );
    downloadBlob(blob, filename);
    showToast(`${format.toUpperCase()} offerte gedownload.`);
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(button, false);
  }
}

/* ---------------------------------------------------------------- settings */

function readPositive(input, label) {
  const value = Number(input.value);
  if (!Number.isFinite(value) || value < 0) {
    showToast(`${label} is ongeldig.`, "error");
    input.focus();
    return null;
  }
  return value;
}

async function handleSaveSettings() {
  const btwRate = readPositive(els.settingBtw, "BTW-percentage");
  const profitMargin = readPositive(els.settingMargin, "Winstmarge");
  const frameBase = readPositive(els.settingFrameBase, "Frame basis");
  const frameM2 = readPositive(els.settingFrameM2, "Frame per m²");
  const frameHeight = readPositive(els.settingFrameHeight, "Hoogte-opslag");
  const backPole = readPositive(els.settingBackPole, "Achterpaalprijs");
  const frontPole = readPositive(els.settingFrontPole, "Middenpaalprijs");
  const validDays = readPositive(els.settingValidDays, "Geldigheidsduur");
  const depositPercentage = readPositive(els.settingDepositPercentage, "Voorschotpercentage");
  const depositDays = readPositive(els.settingDepositDays, "Voorschottermijn");
  const paymentDays = readPositive(els.settingPaymentDays, "Betaaltermijn restant");
  if (
    [
      btwRate,
      profitMargin,
      frameBase,
      frameM2,
      frameHeight,
      backPole,
      frontPole,
      validDays,
      depositPercentage,
      depositDays,
      paymentDays,
    ].some((v) => v === null)
  ) {
    return;
  }

  setBusy(els.saveSettings, true, "Opslaan…");
  try {
    const data = await api("/api/settings", {
      method: "POST",
      body: JSON.stringify({
        btw_rate: btwRate,
        profit_margin: profitMargin,
        frame_base_cost: frameBase,
        frame_cost_per_m2: frameM2,
        frame_height_surcharge_per_cm: frameHeight,
        back_pole_cost_each: backPole,
        front_pole_cost_each: frontPole,
        word_template_path: els.settingTemplate.value.trim(),
        word_save_directory: els.settingSavedir.value.trim(),
        company_name: els.settingCompanyName.value.trim(),
        company_address: els.settingCompanyAddress.value.trim(),
        company_phone: els.settingCompanyPhone.value.trim(),
        company_email: els.settingCompanyEmail.value.trim(),
        company_iban: els.settingCompanyIban.value.trim(),
        quote_valid_days: validDays,
        deposit_percentage: depositPercentage,
        deposit_days: depositDays,
        payment_days: paymentDays,
        quote_notes: els.settingQuoteNotes.value.trim(),
      }),
    });
    store.settings = data.settings;
    loadSettingsIntoForm();
    populateAccessorySelect();
    renderAccessories();
    await recalc();
    showToast("Instellingen opgeslagen.");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(els.saveSettings, false);
  }
}

function renderPriceEditor() {
  if (!els.priceEditor || !store.catalog) return;
  const sections = [
    {
      title: "Dakpanelen (inkoop €/m² excl. BTW)",
      items: store.catalog.roof_panes.map((item) => ({
        table: "roof_panes",
        id: item.id,
        label: item.label,
        value: item.cost_price_per_m2 ?? 0,
        field: "cost_price_per_m2",
        step: "0.01",
      })),
    },
    {
      title: "Zijpanelen (inkoop €/m² excl. BTW)",
      items: store.catalog.side_panes.map((item) => ({
        table: "side_panes",
        id: item.id,
        label: item.label,
        value: item.cost_price_per_m2 ?? 0,
        field: "cost_price_per_m2",
        step: "0.01",
      })),
    },
    {
      title: "Accessoires (inkoop €/stuk excl. BTW)",
      items: store.catalog.accessories.map((item) => ({
        table: "accessories",
        id: item.id,
        label: `${item.name} (${item.unit})`,
        value: item.cost_price ?? 0,
        field: "cost_price",
        step: "0.01",
      })),
    },
  ];

  els.priceEditor.innerHTML = sections
    .map(
      (section) => `
      <details class="price-section" ${section.title.startsWith("Dak") ? "open" : ""}>
        <summary><span>${escapeHtml(section.title)}</span><span class="muted">${section.items.length}</span></summary>
        <div class="price-list">
          ${section.items
            .map(
              (item) => `
            <label class="price-row">
              <span class="price-label">${escapeHtml(item.label)}</span>
              <span class="price-input-wrap">
                <input class="price-input" type="number" min="0" step="${item.step}" value="${escapeHtml(String(item.value))}" data-price-table="${item.table}" data-price-id="${item.id}" data-price-field="${item.field}">
                <button class="btn btn-ghost btn-sm price-save" type="button" data-save-price data-price-table="${item.table}" data-price-id="${item.id}" data-price-field="${item.field}">Opslaan</button>
              </span>
            </label>`
            )
            .join("")}
        </div>
      </details>`
    )
    .join("");
}

async function handlePriceSave(button) {
  const table = button.dataset.priceTable;
  const id = Number(button.dataset.priceId);
  const field = button.dataset.priceField;
  const input = els.priceEditor.querySelector(
    `input[data-price-table="${CSS.escape(table)}"][data-price-id="${CSS.escape(String(id))}"][data-price-field="${CSS.escape(field)}"]`
  );
  if (!input) return;
  const value = Number(input.value);
  if (!Number.isFinite(value) || value < 0) {
    showToast("Prijs moet een positief getal zijn.", "error");
    return;
  }
  setBusy(button, true, "…");
  try {
    await api(`/api/db/${encodeURIComponent(table)}/${id}`, {
      method: "PUT",
      body: JSON.stringify({ fields: { [field]: value } }),
    });
    await loadBootstrap();
    applyConfigToForm();
    renderMaterials();
    renderAccessories();
    renderPriceEditor();
    await recalc();
    showToast("Prijs opgeslagen.");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setBusy(button, false);
  }
}

/* -------------------------------------------------------------- db manager */

function populateDbTableSelect() {
  if (!els.dbTable) return;
  if (!store.tables.length) {
    els.dbTable.innerHTML = '<option value="">Geen tabellen</option>';
    return;
  }
  const current = store.db.table && store.tables.includes(store.db.table)
    ? store.db.table
    : store.tables.includes("accessories")
      ? "accessories"
      : store.tables[0];
  els.dbTable.innerHTML = store.tables
    .map(
      (table) =>
        `<option value="${escapeHtml(table)}"${table === current ? " selected" : ""}>${escapeHtml(table)}</option>`
    )
    .join("");
}

function dbDisplayValue(row, columns) {
  const column = columns.find((entry) => !entry.pk);
  if (!column) return "";
  return row[column.name] ?? "";
}

function renderDbRecordSelect() {
  const rows = store.db.rows;
  if (!rows.length) {
    els.dbRecord.innerHTML = '<option value="">Geen records</option>';
    els.dbRecord.disabled = true;
    store.db.selectedId = null;
    return;
  }
  els.dbRecord.disabled = false;
  els.dbRecord.innerHTML = rows
    .map(
      (row) => `
        <option value="${row.id}">#${row.id} — ${escapeHtml(
          String(dbDisplayValue(row, store.db.columns)).slice(0, 44)
        )}</option>`
    )
    .join("");

  if (
    store.db.selectedId &&
    rows.some((row) => Number(row.id) === Number(store.db.selectedId))
  ) {
    els.dbRecord.value = String(store.db.selectedId);
  } else {
    store.db.selectedId = rows[0].id;
    els.dbRecord.value = String(rows[0].id);
  }
}

function renderDbFields(record) {
  const columns = store.db.columns.filter((column) => !column.pk);
  if (!columns.length) {
    els.dbFields.innerHTML = '<p class="hint">Deze tabel heeft geen bewerkbare kolommen.</p>';
    return;
  }
  els.dbFields.innerHTML = columns
    .map((column) => {
      const label = column.name.replaceAll("_", " ");
      const value = record?.[column.name] ?? "";
      const wide =
        column.name === "config_json" ||
        column.name === "accessories_data" ||
        column.name === "description" ||
        column.name === "address";
      const input =
        column.name === "config_json"
          ? `<textarea data-column="${escapeHtml(column.name)}" rows="4">${escapeHtml(value)}</textarea>`
          : `<input type="text" data-column="${escapeHtml(column.name)}" value="${escapeHtml(value)}">`;
      return `
        <label class="field${wide ? " span-2" : ""}">
          <span>${escapeHtml(label)} <em>${escapeHtml(column.type || "")}</em></span>
          ${input}
        </label>`;
    })
    .join("");
}

function selectedDbRow() {
  return store.db.rows.find(
    (row) => Number(row.id) === Number(store.db.selectedId)
  );
}

function setDbMode(mode) {
  store.db.mode = mode;
  const isCreate = mode === "create";
  els.dbRecordWrap.hidden = isCreate;
  els.dbDelete.disabled = isCreate || !store.db.selectedId;
  if (isCreate) {
    renderDbFields(null);
  } else {
    renderDbFields(selectedDbRow());
  }
  document.querySelectorAll('input[name="db-mode"]').forEach((radio) => {
    radio.checked = radio.value === mode;
  });
}

function setDbStatus(message, state = "") {
  els.dbStatus.textContent = message;
  if (state) {
    els.dbStatus.dataset.state = state;
  } else {
    delete els.dbStatus.dataset.state;
  }
}

async function loadDbTable(table, selectId = null) {
  setDbStatus("Laden…");
  const data = await api(`/api/db/${encodeURIComponent(table)}`);
  store.db.table = table;
  store.db.columns = data.columns;
  store.db.rows = data.rows;

  const preferred = selectId ?? store.db.selectedId;
  const preferredExists = data.rows.some(
    (row) => Number(row.id) === Number(preferred)
  );
  store.db.selectedId = preferredExists ? Number(preferred) : (data.rows[0]?.id ?? null);

  els.dbTable.value = table;
  renderDbRecordSelect();
  setDbMode(store.db.mode);
  setDbStatus(`${data.rows.length} records in ${table}.`);
}

async function ensureDbManager() {
  if (!els.dbTable) return; // DB manager UI not present (non-admin)
  if (!store.tables.length) return;
  if (!store.db.table) {
    await loadDbTable(
      store.tables.includes("accessories") ? "accessories" : store.tables[0]
    );
    return;
  }
  if (!store.db.columns.length) {
    await loadDbTable(store.db.table);
  }
}

function collectDbFields() {
  const fields = {};
  els.dbFields.querySelectorAll("[data-column]").forEach((input) => {
    fields[input.dataset.column] = input.value;
  });
  return fields;
}

async function handleDbSave() {
  if (!store.db.table) return;
  const fields = collectDbFields();
  setBusy(els.dbSave, true, "Opslaan…");
  try {
    let message;
    let savedId = store.db.selectedId;
    if (store.db.mode === "create") {
      const result = await api(`/api/db/${encodeURIComponent(store.db.table)}`, {
        method: "POST",
        body: JSON.stringify({ fields }),
      });
      savedId = result.row?.id ?? null;
      message = "Record aangemaakt.";
    } else {
      if (!store.db.selectedId) {
        throw new Error("Selecteer eerst een record.");
      }
      await api(
        `/api/db/${encodeURIComponent(store.db.table)}/${store.db.selectedId}`,
        {
          method: "PUT",
          body: JSON.stringify({ fields }),
        }
      );
      message = "Record bijgewerkt.";
    }

    await loadDbTable(store.db.table, savedId);
    await refreshBootstrapAfterChange();
    setDbStatus(message, "ok");
    showToast("Database bijgewerkt.");
  } catch (error) {
    setDbStatus(error.message, "error");
    showToast(error.message, "error");
  } finally {
    setBusy(els.dbSave, false);
  }
}

async function handleDbDelete() {
  if (!store.db.table || !store.db.selectedId) {
    showToast("Selecteer eerst een record.", "warn");
    return;
  }
  if (!window.confirm(`Record #${store.db.selectedId} uit ${store.db.table} verwijderen?`)) {
    return;
  }
  const deletedId = store.db.selectedId;
  setBusy(els.dbDelete, true, "Verwijderen…");
  try {
    await api(
      `/api/db/${encodeURIComponent(store.db.table)}/${deletedId}`,
      { method: "DELETE" }
    );
    if (
      store.db.table === "quotes" &&
      Number(store.currentQuoteId) === Number(deletedId)
    ) {
      resetToNewQuote({ clearClient: false });
    }
    await loadDbTable(store.db.table);
    await refreshBootstrapAfterChange();
    setDbStatus(`Record #${deletedId} verwijderd.`, "ok");
    showToast("Record verwijderd.");
  } catch (error) {
    setDbStatus(error.message, "error");
    showToast(error.message, "error");
  } finally {
    setBusy(els.dbDelete, false);
  }
}

async function refreshBootstrapAfterChange() {
  const data = await api("/api/bootstrap");
  applyBootstrap(data);
  await recalc();
}

/* ---------------------------------------------------------------- 3D view */

async function initViewer() {
  try {
    const module = await import("./viewer.js");
    store.viewer = new module.TerraceViewer(els.viewerContainer, {
      modelsBase: "/assets/models/",
      onError: (error) => console.warn("Viewer error", error),
    });
    await store.viewer.load();
    store.viewerReady = true;
    store.viewer.setState(store.config);
    els.viewerLoading.classList.add("is-done");
  } catch (error) {
    console.warn("3D viewer unavailable", error);
    els.viewerLoading.classList.add("is-done");
    els.viewerFallback.hidden = false;
  }
}

/* ------------------------------------------------------------------ draft */

const DRAFT_KEY = "terras.draft.v1";

function saveDraft() {
  try {
    localStorage.setItem(
      DRAFT_KEY,
      JSON.stringify({
        config: store.config,
        client: store.client,
        currentQuoteId: store.currentQuoteId,
        quoteMode: store.quoteMode,
      })
    );
  } catch {
    // Local storage may be unavailable or full; the app still works without it.
  }
}

function loadDraft() {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

/* ----------------------------------------------------------------- events */

function bindEvents() {
  for (const tab of els.tabs) {
    tab.addEventListener("click", () => activateTab(tab.dataset.tab));
  }

  els.applyDimensions.addEventListener("click", applyDimensions);
  [
    [els.dimWidth, "width"],
    [els.dimHeight, "height"],
    [els.dimDepth, "depth"],
  ].forEach(([input, key]) => {
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") applyDimensions();
    });
    input.addEventListener("change", () => {
      if (input.value === "") return;
      const value = Number(input.value);
      if (!Number.isFinite(value)) return;
      const clamped = clampDimension(key, value);
      if (clamped !== value) {
        const limit = DIMENSION_LIMITS[key];
        input.value = String(clamped);
        showToast(
          `${limit.label} is begrensd op ${limit.min}–${limit.max} cm.`,
          "info"
        );
      }
    });
  });

  for (const key of TOGGLE_KEYS) {
    const input = $(`toggle-${key}`);
    if (input) {
      input.addEventListener("change", () => handleToggle(key, input.checked));
    }
  }

  els.materialsList.addEventListener("change", (event) => {
    const select = event.target.closest("select[data-material-key]");
    if (select) handleMaterialChange(select);
  });

  els.quoteMode.addEventListener("change", handleQuoteModeChange);
  els.quoteSelect.addEventListener("change", handleQuoteSelectChange);

  els.addAccessory.addEventListener("click", () => {
    const id = els.accessorySelect.value;
    if (!id) {
      showToast("Geen accessoire gekozen.", "warn");
      return;
    }
    const current = Number(store.config.accessories[id] || 0);
    store.config.accessories[id] = current + 1;
    renderAccessories();
    touch();
  });
  els.accessoriesList.addEventListener("click", handleAccessoryListClick);

  els.discount.addEventListener("input", () => {
    store.config.discount = Math.max(0, Number(els.discount.value) || 0);
    touch();
  });

  els.toggleDetails.addEventListener("click", () => {
    store.showDetails = !store.showDetails;
    renderSummary();
  });

  els.saveQuote.addEventListener("click", handleSave);
  els.quickSave.addEventListener("click", handleSave);

  const logoutBtn = document.getElementById('logout-btn');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', async () => {
      try { await api('/api/auth/logout', { method: 'POST' }); } catch {}
      window.location.href = '/login';
    });
  }
  els.exportWord.addEventListener("click", () => handleExport("docx"));
  els.exportPdf.addEventListener("click", () => handleExport("pdf"));

  els.refreshQuotes.addEventListener("click", () => {
    refreshQuotes()
      .then(() => showToast("Offertes vernieuwd."))
      .catch((error) => showToast(error.message, "error"));
  });
  els.quotesList.addEventListener("click", handleQuotesListClick);

  els.saveSettings.addEventListener("click", handleSaveSettings);
  if (els.priceEditor) {
    els.priceEditor.addEventListener("click", (event) => {
      const button = event.target.closest("[data-save-price]");
      if (button) handlePriceSave(button);
    });
  }

  if (els.dbTable) {
    els.dbTable.addEventListener("change", () => {
      loadDbTable(els.dbTable.value).catch((error) =>
        setDbStatus(error.message, "error")
      );
    });
  }
  if (els.dbRefresh) {
    els.dbRefresh.addEventListener("click", () => {
      if (store.db.table) {
        loadDbTable(store.db.table).catch((error) =>
          setDbStatus(error.message, "error")
        );
      }
    });
  }
  const dbNew = document.getElementById('db-new');
  if (dbNew) {
    dbNew.addEventListener('click', () => {
      setDbMode('create');
      const first = els.dbFields.querySelector('[data-column]');
      if (first) first.focus();
    });
  }
  if (els.dbRecord) {
    els.dbRecord.addEventListener("change", () => {
      store.db.selectedId = Number(els.dbRecord.value) || null;
      setDbMode("edit");
    });
  }
  document.querySelectorAll('input[name="db-mode"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      if (radio.checked) setDbMode(radio.value);
    });
  });
  if (els.dbSave) els.dbSave.addEventListener("click", handleDbSave);
  if (els.dbDelete) els.dbDelete.addEventListener("click", handleDbDelete);

  els.viewerReset.addEventListener("click", () => {
    if (store.viewer) store.viewer.resetCamera();
  });

  bindAdmin();

  // Client fields are draft data as well.
  [els.clientName, els.clientAddress, els.clientPhone, els.clientEmail].forEach(
    (input) => {
      input.addEventListener("input", () => {
        syncClientFromForm();
        setSaveStatus("dirty", "Niet-opgeslagen wijzigingen");
        saveDraft();
      });
    }
  );
}

/* -------------------------------------------------------------------- init */

async function init() {
  cacheElements();
  bindEvents();

  try {
    const data = await api("/api/bootstrap");
    applyBootstrap(data);

    const draft = loadDraft();
    let config = data.defaults;
    if (draft?.config) {
      config = mergeConfig(data.defaults, draft.config);
    }
    if (draft?.client) {
      store.client = {
        name: draft.client.name || "",
        address: draft.client.address || "",
        phone: draft.client.phone || "",
        email: draft.client.email || "",
      };
    }
    store.config = config;
    store.currentQuoteId = draft?.currentQuoteId ?? null;
    store.quoteMode = store.currentQuoteId ? "old" : "new";

    let loadedQuote = false;
    if (store.currentQuoteId) {
      try {
        loadedQuote = await loadQuote(store.currentQuoteId, {
          silent: true,
          skipDraft: true,
        });
      } catch {
        store.currentQuoteId = null;
        store.quoteMode = "new";
      }
    }

    // A new quote always starts with the left panel off, even when an old
    // draft still has it enabled. Saved quotes keep their own configuration.
    if (!loadedQuote) {
      store.config.elements.left_pane = false;
    }

    applyConfigToForm();
    renderMaterials();
    renderAccessories();
    renderQuotes();
    renderQuoteSelect();
    syncQuoteModeUI();

    if (!loadedQuote) {
      await recalc();
      setSaveStatus("draft", "Concept");
    }

    initViewer();
  } catch (error) {
    showToast(`App kon niet starten: ${error.message}`, "error", 9000);
    els.viewerLoading.classList.add("is-done");
    els.viewerFallback.hidden = false;
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}

/* ------------------------------------------------------------------- admin */

function usersBody() { return document.getElementById('users-body'); }

async function loadUsers() {
  const body = usersBody();
  if (!body) return;
  body.innerHTML = '<tr><td colspan="5" class="muted">Laden…</td></tr>';
  const data = await api('/api/admin/users');
  renderUsers(data.users || []);
}

function renderUsers(users) {
  const body = usersBody();
  if (!body) return;
  if (!users.length) {
    body.innerHTML = '<tr><td colspan="5" class="muted">Geen gebruikers.</td></tr>';
    return;
  }
  body.innerHTML = users.map((u) => `
    <tr data-user-id="${u.id}">
      <td>
        <input class="inline-input user-name" type="text" value="${escapeHtml(u.username)}">
      </td>
      <td>
        <select class="inline-input user-role">
          <option value="verkoper" ${u.role === 'verkoper' ? 'selected' : ''}>Verkoper</option>
          <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Admin</option>
        </select>
      </td>
      <td>
        <label class="inline-check"><input type="checkbox" class="user-active" ${u.active ? 'checked' : ''}> <span>${u.active ? 'Actief' : 'Uit'}</span></label>
      </td>
      <td>
        <input class="inline-input user-password" type="password" placeholder="Nieuw wachtwoord">
      </td>
      <td class="row-actions">
        <button class="btn btn-ghost btn-sm" data-user-action="save" type="button">Opslaan</button>
        <button class="btn btn-danger btn-sm" data-user-action="delete" type="button">Verwijder</button>
      </td>
    </tr>`).join('');
}

async function handleCreateUser() {
  const nameEl = document.getElementById('new-user-name');
  const roleEl = document.getElementById('new-user-role');
  const passEl = document.getElementById('new-user-password');
  if (!nameEl) return;
  const username = nameEl.value.trim();
  const role = roleEl.value;
  const password = passEl.value;
  if (!username) { showToast('Gebruikersnaam is verplicht.', 'error'); return; }
  if (!password || password.length < 6) { showToast('Wachtwoord moet minstens 6 tekens zijn.', 'error'); return; }
  const btn = document.getElementById('new-user-create');
  setBusy(btn, true, 'Aanmaken…');
  try {
    await api('/api/admin/users', { method: 'POST', body: JSON.stringify({ username, password, role }) });
    nameEl.value = ''; passEl.value = ''; roleEl.value = 'verkoper';
    await loadUsers();
    showToast('Gebruiker aangemaakt.');
  } catch (error) {
    showToast(error.message, 'error');
  } finally {
    setBusy(btn, false);
  }
}

async function handleUsersClick(event) {
  const btn = event.target.closest('[data-user-action]');
  if (!btn) return;
  const row = btn.closest('[data-user-id]');
  if (!row) return;
  const userId = Number(row.dataset.userId);
  const action = btn.dataset.userAction;
  if (action === 'save') {
    const payload = {
      username: row.querySelector('.user-name').value.trim(),
      role: row.querySelector('.user-role').value,
      active: row.querySelector('.user-active').checked,
    };
    const pw = row.querySelector('.user-password').value;
    if (pw) payload.password = pw;
    setBusy(btn, true, 'Opslaan…');
    try {
      await api(`/api/admin/users/${userId}`, { method: 'PUT', body: JSON.stringify(payload) });
      row.querySelector('.user-password').value = '';
      await loadUsers();
      showToast('Gebruiker bijgewerkt.');
    } catch (error) {
      showToast(error.message, 'error');
    } finally {
      setBusy(btn, false);
    }
  } else if (action === 'delete') {
    if (!window.confirm('Deze gebruiker verwijderen?')) return;
    setBusy(btn, true, '…');
    try {
      await api(`/api/admin/users/${userId}`, { method: 'DELETE' });
      await loadUsers();
      showToast('Gebruiker verwijderd.');
    } catch (error) {
      showToast(error.message, 'error');
    } finally {
      setBusy(btn, false);
    }
  }
}

function bindAdmin() {
  const createBtn = document.getElementById('new-user-create');
  if (createBtn) createBtn.addEventListener('click', handleCreateUser);
  const refresh = document.getElementById('admin-refresh');
  if (refresh) refresh.addEventListener('click', () => loadUsers().catch((e)=>showToast(e.message,'error')));
  const body = usersBody();
  if (body) body.addEventListener('click', handleUsersClick);
}
