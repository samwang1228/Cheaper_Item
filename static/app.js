/**
 * Frontend controller for the Cheaper Item local web UI with ZH/EN i18n support.
 */

const searchForm = document.getElementById("searchForm");
const queryInput = document.getElementById("queryInput");
const minPriceInput = document.getElementById("minPrice");
const maxPriceInput = document.getElementById("maxPrice");
const excludeInput = document.getElementById("excludeInput");
const sortSelect = document.getElementById("sortSelect");
const strictToggle = document.getElementById("strictToggle");
const searchBtn = document.getElementById("searchBtn");
const relaxBtn = document.getElementById("relaxBtn");

const statusSection = document.getElementById("statusSection");
const platformStatusGrid = document.getElementById("platformStatusGrid");
const summarySection = document.getElementById("summarySection");
const statTotal = document.getElementById("statTotal");
const statMin = document.getElementById("statMin");
const statMax = document.getElementById("statMax");
const loadingSection = document.getElementById("loadingSection");
const emptySection = document.getElementById("emptySection");
const emptyTitle = document.getElementById("emptyTitle");
const emptyDesc = document.getElementById("emptyDesc");
const resultsContainer = document.getElementById("resultsContainer");

const viewListBtn = document.getElementById("viewListBtn");
const viewGridBtn = document.getElementById("viewGridBtn");
const historyBar = document.getElementById("historyBar");
const historyChips = document.getElementById("historyChips");
const langZhBtn = document.getElementById("langZhBtn");
const langEnBtn = document.getElementById("langEnBtn");

const HISTORY_KEY = "cheaper_item_history";
const LANG_KEY = "cheaper_item_lang";

const I18N = {
  zh: {
    pageTitle: "Cheaper Item｜跨平台比價搜尋器",
    subtitle: "跨平台即時搜尋，從最便宜開始列出",
    queryPlaceholder: "輸入想比價的商品名稱，例如：AirPods Pro、羅技滑鼠、Switch...",
    searchBtn: "開始比價",
    searchingBtn: "搜尋中...",
    minPriceLabel: "最低價 (NT$)",
    minPricePlaceholder: "例：1000",
    maxPriceLabel: "最高價 (NT$)",
    maxPricePlaceholder: "例：10000",
    excludeLabel: "排除關鍵字（過濾配件，空白或逗號分隔）",
    excludePlaceholder: "例：保護套 殼 貼 充電線",
    sortLabel: "排序",
    sortAsc: "價格：低 → 高",
    sortUnitAsc: "單價：低 → 高（每瓶/每入）",
    sortDesc: "價格：高 → 低",
    platformsLabel: "搜尋平台：",
    googleTooltip: "透過 Google 購物一次聚合 momo、蝦皮、博客來、樂天等平台",
    platGoogle: "Google 購物（momo/蝦皮等）",
    platPchome: "PChome 24h",
    platYahoo: "Yahoo 購物中心",
    platMomo: "momo 直連",
    platShopee: "蝦皮直連",
    strictTooltip: "要求商品標題包含所有關鍵字與規格（如 600ml），過濾不相關商品",
    strictLabel: "精準比對",
    historyLabel: "最近搜尋：",
    statTotalLabel: "符合商品",
    statMinLabel: "最低價格",
    statMaxLabel: "最高價格",
    viewList: "☰ 清單",
    viewGrid: "⊞ 卡片",
    loadingText: "正在同步搜尋各大平台，請稍候...",
    emptyTitle: "找不到符合條件的商品",
    emptyDescStrict: "精準比對下沒有完全符合所有字詞與規格的商品，可以改用寬鬆比對，或點上方「原站搜尋 ↗」直接查看。",
    emptyDescRelaxed: "試著調整關鍵字、放寬價格區間，或點上方「原站搜尋 ↗」直接查看。",
    relaxBtn: "改用寬鬆比對重新搜尋",
    selectPlatformAlert: "請至少勾選一個搜尋平台！",
    errorTitle: "搜尋發生錯誤",
    errorDescPrefix: "無法取得搜尋結果：",
    visitSite: "原站搜尋 ↗",
    foundCount: (n, ms) => `找到 ${n} 筆（${ms} ms）`,
    totalItems: (n) => `${n} 件`,
    cheapestBadge: "👑 最便宜",
    cheapestUnitBadge: "👑 單價最便宜",
    unitPriceLabel: (unitPrice, label, count) => `每${label} NT$ ${unitPrice}（共 ${count} ${label}）`,
    directBtn: "⚡ 直連",
    directBtnTooltip: "消耗 1 次 SerpApi 額度直接跳轉電商真實商品頁（會快取）",
    unavailableFallback: "暫時無法取得資料",
    platformNames: {
      google_shopping: "Google 購物（跨平台）",
      pchome: "PChome 24h",
      yahoo: "Yahoo 購物中心",
      momo: "momo 購物網",
      shopee: "蝦皮購物",
    },
  },
  en: {
    pageTitle: "Cheaper Item — Cross-Platform Price Comparison",
    subtitle: "Search multiple e-commerce platforms concurrently, cheapest first",
    queryPlaceholder: "Enter a product keyword, e.g. AirPods Pro, Logitech mouse, Switch...",
    searchBtn: "Search",
    searchingBtn: "Searching...",
    minPriceLabel: "Min Price (NT$)",
    minPricePlaceholder: "e.g. 1000",
    maxPriceLabel: "Max Price (NT$)",
    maxPricePlaceholder: "e.g. 10000",
    excludeLabel: "Exclude Keywords (filter accessories, space or comma separated)",
    excludePlaceholder: "e.g. case cover cable",
    sortLabel: "Sort",
    sortAsc: "Price: Low → High",
    sortUnitAsc: "Unit Price: Low → High",
    sortDesc: "Price: High → Low",
    platformsLabel: "Platforms:",
    googleTooltip: "Aggregates momo, Shopee, Books.com.tw, Rakuten, Coupang via Google Shopping",
    platGoogle: "Google Shopping (momo/Shopee)",
    platPchome: "PChome 24h",
    platYahoo: "Yahoo Shopping",
    platMomo: "momo Direct",
    platShopee: "Shopee Direct",
    strictTooltip: "Require all query keywords and specs (e.g. 600ml) to appear in titles",
    strictLabel: "Strict Match",
    historyLabel: "Recent:",
    statTotalLabel: "Matched",
    statMinLabel: "Lowest",
    statMaxLabel: "Highest",
    viewList: "☰ List",
    viewGrid: "⊞ Grid",
    loadingText: "Searching platforms concurrently...",
    emptyTitle: "No matching products found",
    emptyDescStrict: "No items matched every keyword in Strict Mode. Try Relaxed Mode or click 'Open Site ↗' above.",
    emptyDescRelaxed: "Try adjusting your keyword, widening the price range, or clicking 'Open Site ↗' above.",
    relaxBtn: "Retry with Relaxed Match",
    selectPlatformAlert: "Please select at least one platform!",
    errorTitle: "Search Error",
    errorDescPrefix: "Failed to fetch search results: ",
    visitSite: "Open Site ↗",
    foundCount: (n, ms) => `${n} items (${ms} ms)`,
    totalItems: (n) => `${n} items`,
    cheapestBadge: "👑 Cheapest",
    cheapestUnitBadge: "👑 Best Unit Price",
    unitPriceLabel: (unitPrice, label, count) => `NT$ ${unitPrice} / ${label} (${count})`,
    directBtn: "⚡ Direct",
    directBtnTooltip: "Uses 1 SerpApi credit to jump directly to the merchant page (cached)",
    unavailableFallback: "Temporarily unavailable",
    platformNames: {
      google_shopping: "Google Shopping",
      pchome: "PChome 24h",
      yahoo: "Yahoo Shopping",
      momo: "momo Shopping",
      shopee: "Shopee TW",
    },
  },
};

let currentView = "list";
let currentLang = localStorage.getItem(LANG_KEY) === "en" ? "en" : "zh";
let lastSearchData = null;

/**
 * Return the active translation bundle for the current language.
 * @returns {object} Translation dictionary for ``currentLang``.
 */
function t() {
  return I18N[currentLang];
}

/**
 * Return the localized display name for a platform ID.
 * @param {string} platformId - Platform identifier.
 * @param {string} fallback - Fallback display name from API.
 * @returns {string} Localized platform name.
 */
function getPlatformLabel(platformId, fallback) {
  return t().platformNames[platformId] || fallback;
}

/**
 * Apply the selected UI language to all static elements and re-render cached results.
 * @param {"zh"|"en"} lang - Target language code.
 */
function applyLanguage(lang) {
  currentLang = lang === "en" ? "en" : "zh";
  localStorage.setItem(LANG_KEY, currentLang);
  document.documentElement.lang = currentLang === "en" ? "en" : "zh-Hant";
  document.title = t().pageTitle;

  langZhBtn.classList.toggle("active", currentLang === "zh");
  langEnBtn.classList.toggle("active", currentLang === "en");

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (typeof t()[key] === "string") {
      el.textContent = t()[key];
    }
  });

  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    const key = el.getAttribute("data-i18n-placeholder");
    if (typeof t()[key] === "string") {
      el.setAttribute("placeholder", t()[key]);
    }
  });

  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    const key = el.getAttribute("data-i18n-title");
    if (typeof t()[key] === "string") {
      el.setAttribute("title", t()[key]);
    }
  });

  if (lastSearchData) {
    renderResults(lastSearchData);
  }
}

/**
 * Format a numeric value as a localized TWD currency string.
 * @param {number|null|undefined} num - Price in TWD.
 * @returns {string} Formatted currency string or "-" when empty.
 */
function formatTWD(num) {
  if (num === null || num === undefined) return "-";
  return `NT$ ${Number(num).toLocaleString("zh-TW")}`;
}

/**
 * Escape HTML special characters to prevent XSS when rendering API text.
 * @param {string} str - Raw text string.
 * @returns {string} HTML-escaped string.
 */
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/**
 * Switch the results layout between list view and card grid view.
 * @param {"list"|"grid"} view - Target layout mode.
 */
function setView(view) {
  currentView = view;
  viewListBtn.classList.toggle("active", view === "list");
  viewGridBtn.classList.toggle("active", view === "grid");
  resultsContainer.className = view === "list" ? "results-list" : "results-grid";
}

/**
 * Load recent search keywords from browser localStorage.
 * @returns {string[]} Array of recent search queries.
 */
function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
  } catch {
    return [];
  }
}

/**
 * Prepend a query to search history (deduplicated, capped at 8 entries) and re-render.
 * @param {string} query - Search keyword to save.
 */
function saveHistory(query) {
  const list = loadHistory().filter((q) => q !== query);
  list.unshift(query);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, 8)));
  renderHistory();
}

/**
 * Render clickable recent search history chips below the search form.
 */
function renderHistory() {
  const list = loadHistory();
  if (!list.length) {
    historyBar.classList.add("hidden");
    return;
  }
  historyBar.classList.remove("hidden");
  historyChips.innerHTML = list
    .map((q) => `<button type="button" class="history-chip">${escapeHtml(q)}</button>`)
    .join("");
  historyChips.querySelectorAll(".history-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      queryInput.value = btn.textContent;
      performSearch();
    });
  });
}

/**
 * Collect the list of currently checked platform IDs from the filter bar.
 * @returns {string[]} Selected platform IDs.
 */
function getSelectedPlatforms() {
  return Array.from(
    document.querySelectorAll("#platformCheckboxes input[type='checkbox']:checked")
  ).map((cb) => cb.value);
}

/**
 * Submit the active search parameters to ``/api/search`` and render results.
 * @returns {Promise<void>}
 */
async function performSearch() {
  const query = queryInput.value.trim();
  if (!query) return;

  const platforms = getSelectedPlatforms();
  if (!platforms.length) {
    alert(t().selectPlatformAlert);
    return;
  }

  saveHistory(query);

  const params = new URLSearchParams({
    q: query,
    platforms: platforms.join(","),
    sort: sortSelect.value,
    strict: strictToggle.checked ? "true" : "false",
  });
  if (minPriceInput.value.trim() !== "") params.set("min_price", minPriceInput.value.trim());
  if (maxPriceInput.value.trim() !== "") params.set("max_price", maxPriceInput.value.trim());
  if (excludeInput.value.trim() !== "") params.set("exclude", excludeInput.value.trim());

  searchBtn.disabled = true;
  searchBtn.querySelector(".btn-text").textContent = t().searchingBtn;
  loadingSection.classList.remove("hidden");
  statusSection.classList.add("hidden");
  summarySection.classList.add("hidden");
  emptySection.classList.add("hidden");
  resultsContainer.innerHTML = "";

  try {
    const resp = await fetch(`/api/search?${params.toString()}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    lastSearchData = data;
    renderResults(data);
  } catch (err) {
    lastSearchData = null;
    emptyTitle.textContent = t().errorTitle;
    emptyDesc.textContent = `${t().errorDescPrefix}${err.message}`;
    relaxBtn.classList.add("hidden");
    emptySection.classList.remove("hidden");
  } finally {
    loadingSection.classList.add("hidden");
    searchBtn.disabled = false;
    searchBtn.querySelector(".btn-text").textContent = t().searchBtn;
  }
}

/**
 * Render platform status cards, summary statistics, and sorted product cards.
 * @param {object} data - JSON payload returned by ``/api/search``.
 */
function renderResults(data) {
  statusSection.classList.remove("hidden");
  platformStatusGrid.innerHTML = data.platforms
    .map((p) => {
      const warnClass = p.ok ? "" : "status-warn";
      const dotClass = p.ok ? "dot-ok" : "dot-warn";
      const displayName = getPlatformLabel(p.platform_id, p.platform_name);
      const metaText = p.ok
        ? `${t().foundCount(p.count, p.elapsed_ms)}${p.message ? ` · ${escapeHtml(p.message)}` : ""}`
        : escapeHtml(p.message || t().unavailableFallback);
      return `
        <div class="status-card ${warnClass}">
          <div class="status-card-top">
            <span class="status-name">
              <span class="dot ${dotClass}"></span>
              ${escapeHtml(displayName)}
            </span>
            <a class="status-link" href="${escapeHtml(p.search_url)}" target="_blank" rel="noopener noreferrer">
              ${escapeHtml(t().visitSite)}
            </a>
          </div>
          <div class="status-meta">${metaText}</div>
        </div>
      `;
    })
    .join("");

  if (!data.items.length) {
    emptyTitle.textContent = t().emptyTitle;
    emptyDesc.textContent = strictToggle.checked ? t().emptyDescStrict : t().emptyDescRelaxed;
    relaxBtn.classList.toggle("hidden", !strictToggle.checked);
    summarySection.classList.add("hidden");
    resultsContainer.innerHTML = "";
    emptySection.classList.remove("hidden");
    return;
  }
  emptySection.classList.add("hidden");
  relaxBtn.classList.add("hidden");

  summarySection.classList.remove("hidden");
  statTotal.textContent = t().totalItems(data.total);
  statMin.textContent = formatTWD(data.min_price);
  statMax.textContent = formatTWD(data.max_price);

  const sortMode = sortSelect.value;
  const isCheapestSort = sortMode === "price_asc" || sortMode === "unit_price_asc";
  const cheapestLabel =
    sortMode === "unit_price_asc" ? t().cheapestUnitBadge : t().cheapestBadge;

  resultsContainer.className = currentView === "list" ? "results-list" : "results-grid";
  resultsContainer.innerHTML = data.items
    .map((item, idx) => {
      const isCheapest =
        isCheapestSort &&
        idx === 0 &&
        (sortMode !== "unit_price_asc" || item.unit_price !== null);
      const displayPlatform = getPlatformLabel(item.platform_id, item.platform_name);
      const discountPct =
        item.original_price && item.original_price > item.price
          ? Math.round((1 - item.price / item.original_price) * 100)
          : 0;

      const thumbHtml = item.image_url
        ? `<img src="${escapeHtml(item.image_url)}" alt="" loading="lazy" onerror="this.outerHTML='<span class=thumb-placeholder>🛍️</span>'" />`
        : `<span class="thumb-placeholder">🛍️</span>`;

      const unitPriceHtml =
        item.unit_price !== null && item.unit_price !== undefined && item.unit_count
          ? `<div class="unit-price-tag">${escapeHtml(t().unitPriceLabel(item.unit_price, item.unit_label || "入", item.unit_count))}</div>`
          : "";

      const directBtnHtml = item.direct_url
        ? `<a class="direct-btn" href="${escapeHtml(item.direct_url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(t().directBtnTooltip)}">${escapeHtml(t().directBtn)}</a>`
        : "";

      return `
        <div class="product-card ${isCheapest ? "cheapest" : ""}" data-url="${escapeHtml(item.url)}">
          <div class="rank-col">#${idx + 1}</div>
          <div class="thumb-wrap">${thumbHtml}</div>
          <div class="info-col">
            <div class="badges-row">
              <span class="platform-badge platform-${escapeHtml(item.platform_id)}">${escapeHtml(displayPlatform)}</span>
              ${item.source_name ? `<span class="source-badge">${escapeHtml(item.source_name)}</span>` : ""}
              ${isCheapest ? `<span class="cheapest-badge">${escapeHtml(cheapestLabel)}</span>` : ""}
              ${discountPct >= 5 ? `<span class="discount-badge">-${discountPct}%</span>` : ""}
            </div>
            <a class="product-title" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>
          </div>
          <div class="price-col">
            <div class="price-main">${formatTWD(item.price)}</div>
            ${item.original_price ? `<div class="price-orig">${formatTWD(item.original_price)}</div>` : ""}
            ${unitPriceHtml}
            ${directBtnHtml}
          </div>
        </div>
      `;
    })
    .join("");

  resultsContainer.querySelectorAll(".product-card").forEach((card) => {
    card.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      const targetUrl = card.getAttribute("data-url");
      if (targetUrl) {
        window.open(targetUrl, "_blank", "noopener,noreferrer");
      }
    });
  });
}

// Initialize platform chip toggle handlers
document.querySelectorAll(".chip-toggle").forEach((label) => {
  const cb = label.querySelector("input[type='checkbox']");
  label.addEventListener("click", (e) => {
    e.preventDefault();
    cb.checked = !cb.checked;
    label.classList.toggle("active", cb.checked);
  });
});

langZhBtn.addEventListener("click", () => applyLanguage("zh"));
langEnBtn.addEventListener("click", () => applyLanguage("en"));

viewListBtn.addEventListener("click", () => setView("list"));
viewGridBtn.addEventListener("click", () => setView("grid"));

/**
 * Sort cached search results in-place according to the active sort selector.
 */
function resortCachedResults() {
  if (!lastSearchData || !lastSearchData.items.length) return;
  const mode = sortSelect.value;
  lastSearchData.items.sort((a, b) => {
    if (mode === "unit_price_asc") {
      const aHas = a.unit_price !== null && a.unit_price !== undefined ? 0 : 1;
      const bHas = b.unit_price !== null && b.unit_price !== undefined ? 0 : 1;
      if (aHas !== bHas) return aHas - bHas;
      const aVal = aHas === 0 ? a.unit_price : a.price;
      const bVal = bHas === 0 ? b.unit_price : b.price;
      if (aVal !== bVal) return aVal - bVal;
      return a.price - b.price;
    }
    return mode === "price_desc" ? b.price - a.price : a.price - b.price;
  });
  renderResults(lastSearchData);
}

sortSelect.addEventListener("change", resortCachedResults);

searchForm.addEventListener("submit", (e) => {
  e.preventDefault();
  performSearch();
});

relaxBtn.addEventListener("click", () => {
  strictToggle.checked = false;
  performSearch();
});

// Press "/" anywhere outside an input to focus the search box
document.addEventListener("keydown", (e) => {
  if (e.key === "/" && document.activeElement.tagName !== "INPUT") {
    e.preventDefault();
    queryInput.focus();
  }
});

applyLanguage(currentLang);
renderHistory();
