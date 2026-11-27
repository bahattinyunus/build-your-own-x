(() => {
  const STORAGE_KEY = "byox_user_progress_v1";
  const THEME_KEY = "byox_theme_v1";

  const state = {
    dataset: null,
    search: "",
    category: null,
    languages: new Set(),
    format: "all", // all | article | video
    status: "all", // all | bookmarked | completed | unread
    sort: "category", // category | title | language
    view: "grid", // grid | list
    showAllLanguages: false,
    bookmarks: new Set(),
    completed: new Set(),
  };

  const el = {
    categoryList: document.getElementById("categoryList"),
    languageChips: document.getElementById("languageChips"),
    toggleAllLangsBtn: document.getElementById("toggleAllLangsBtn"),
    clearCategoryBtn: document.getElementById("clearCategoryBtn"),
    clearLangBtn: document.getElementById("clearLangBtn"),
    searchInput: document.getElementById("searchInput"),
    sortSelect: document.getElementById("sortSelect"),
    tutorialsContainer: document.getElementById("tutorialsContainer"),
    emptyState: document.getElementById("emptyState"),
    resultsCount: document.getElementById("resultsCount"),
    activeFilters: document.getElementById("activeFilters"),
    resetAllBtn: document.getElementById("resetAllBtn"),
    emptyResetBtn: document.getElementById("emptyResetBtn"),
    progressText: document.getElementById("progressText"),
    statTotal: document.getElementById("statTotal"),
    statCategories: document.getElementById("statCategories"),
    statLanguages: document.getElementById("statLanguages"),
    statVideos: document.getElementById("statVideos"),
    themeToggle: document.getElementById("themeToggle"),
    themeIcon: document.getElementById("themeIcon"),
    randomBtn: document.getElementById("randomBtn"),
    randomModal: document.getElementById("randomModal"),
    randomModalBody: document.getElementById("randomModalBody"),
    pickAnotherBtn: document.getElementById("pickAnotherBtn"),
    openRandomLink: document.getElementById("openRandomLink"),
    statsBtn: document.getElementById("statsBtn"),
    statsModal: document.getElementById("statsModal"),
    statsModalBody: document.getElementById("statsModalBody"),
    exportProgressBtn: document.getElementById("exportProgressBtn"),
    importProgressInput: document.getElementById("importProgressInput"),
    resetProgressBtn: document.getElementById("resetProgressBtn"),
  };

  function escapeHtml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function loadProgress() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed.bookmarks)) state.bookmarks = new Set(parsed.bookmarks);
      if (Array.isArray(parsed.completed)) state.completed = new Set(parsed.completed);
    } catch {
      // Ignore malformed storage
    }
  }

  function saveProgress() {
    const payload = {
      bookmarks: [...state.bookmarks],
      completed: [...state.completed],
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    updateProgressUI();
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    const prefersLight = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;
    const theme = saved || (prefersLight ? "light" : "dark");
    applyTheme(theme);
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    el.themeIcon.innerHTML = theme === "dark" ? "&#x2600;" : "&#x1F319;";
    localStorage.setItem(THEME_KEY, theme);
  }

  function updateProgressUI() {
    if (!state.dataset) return;
    const total = state.dataset.stats.total_tutorials;
    const done = state.completed.size;
    el.progressText.textContent = `${done} / ${total} completed`;
  }

  function getFilteredTutorials() {
    if (!state.dataset) return [];
    const terms = state.search.trim().toLowerCase().split(/\s+/).filter(Boolean);

    let list = state.dataset.tutorials.filter((t) => {
      if (state.category && t.category_slug !== state.category) return false;
      if (state.languages.size > 0 && !t.languages.some((l) => state.languages.has(l))) return false;
      if (state.format === "video" && !t.is_video) return false;
      if (state.format === "article" && t.is_video) return false;

      if (state.status === "bookmarked" && !state.bookmarks.has(t.id)) return false;
      if (state.status === "completed" && !state.completed.has(t.id)) return false;
      if (state.status === "unread" && state.completed.has(t.id)) return false;

      if (terms.length > 0) {
        const hay = `${t.title} ${t.category} ${t.raw_language} ${t.languages.join(" ")} ${t.domain}`.toLowerCase();
        if (!terms.every((term) => hay.includes(term))) return false;
      }
      return true;
    });

    if (state.sort === "title") {
      list = [...list].sort((a, b) => a.title.localeCompare(b.title));
    } else if (state.sort === "language") {
      list = [...list].sort((a, b) => (a.languages[0] || "").localeCompare(b.languages[0] || ""));
    }
    return list;
  }

  function renderCategories() {
    const html = state.dataset.categories
      .map((cat) => {
        const active = state.category === cat.slug ? "active" : "";
        const descAttr = cat.description ? ` title="${escapeHtml(cat.description)}"` : "";
        return `
          <li>
            <button class="category-item ${active}" data-cat="${escapeHtml(cat.slug)}" type="button"${descAttr}>
              <span>${escapeHtml(cat.name)}</span>
              <span class="category-count">${cat.count}</span>
            </button>
          </li>
        `;
      })
      .join("");
    el.categoryList.innerHTML = html;
    el.clearCategoryBtn.hidden = !state.category;
  }

  function renderLanguages() {
    const langs = state.showAllLanguages
      ? state.dataset.languages
      : state.dataset.languages.slice(0, 14);

    el.languageChips.innerHTML = langs
      .map((lang) => {
        const active = state.languages.has(lang.name) ? "active" : "";
        return `
          <button class="lang-chip ${active}" data-lang="${escapeHtml(lang.name)}" type="button">
            <span>${escapeHtml(lang.name)}</span>
            <span class="chip-count">${lang.count}</span>
          </button>
        `;
      })
      .join("");

    el.clearLangBtn.hidden = state.languages.size === 0;
    const totalLangs = state.dataset.languages.length;
    el.toggleAllLangsBtn.textContent = state.showAllLanguages
      ? "Show fewer languages"
      : `Show all ${totalLangs} languages`;
  }

  function renderActiveFilters() {
    const tags = [];
    if (state.category) {
      const cat = state.dataset.categories.find((c) => c.slug === state.category);
      if (cat) tags.push(`Category: ${cat.name}`);
    }
    for (const lang of state.languages) {
      tags.push(`Lang: ${lang}`);
    }
    if (state.format !== "all") tags.push(`Format: ${state.format}`);
    if (state.status !== "all") tags.push(`Status: ${state.status}`);
    if (state.search.trim()) tags.push(`Search: "${state.search.trim()}"`);

    el.activeFilters.innerHTML = tags
      .map((t) => `<span class="filter-tag">${escapeHtml(t)}</span>`)
      .join("");
    el.resetAllBtn.hidden = tags.length === 0;
  }

  function renderCardHTML(t) {
    const isBookmarked = state.bookmarks.has(t.id);
    const isCompleted = state.completed.has(t.id);
    const langsHtml = t.languages
      .map(
        (l) =>
          `<button class="lang-tag" data-quick-lang="${escapeHtml(l)}" type="button" title="Filter by ${escapeHtml(l)}">${escapeHtml(l)}</button>`
      )
      .join("");

    return `
      <article class="card ${isCompleted ? "completed" : ""}" data-id="${escapeHtml(t.id)}">
        <div>
          <div class="card-top">
            <button class="category-badge" data-quick-cat="${escapeHtml(t.category_slug)}" type="button" title="Filter by ${escapeHtml(t.category)}">
              ${escapeHtml(t.category)}
            </button>
            ${t.is_video ? '<span class="video-badge">Video</span>' : ""}
          </div>
          <h3 class="card-title">
            <a href="${escapeHtml(t.url)}" target="_blank" rel="noopener noreferrer">
              ${escapeHtml(t.title)}
            </a>
          </h3>
          <div class="card-domain">${escapeHtml(t.domain)}</div>
        </div>
        <div class="card-footer">
          <div class="card-langs">${langsHtml}</div>
          <div class="card-actions">
            <button
              class="icon-action ${isBookmarked ? "active-bookmark" : ""}"
              data-action="bookmark"
              data-id="${escapeHtml(t.id)}"
              type="button"
              aria-pressed="${isBookmarked}"
              title="${isBookmarked ? "Remove bookmark" : "Bookmark tutorial"}"
            >
              ${isBookmarked ? "&#9733;" : "&#9734;"}
            </button>
            <button
              class="icon-action ${isCompleted ? "active-complete" : ""}"
              data-action="complete"
              data-id="${escapeHtml(t.id)}"
              type="button"
              aria-pressed="${isCompleted}"
              title="${isCompleted ? "Mark as unread" : "Mark as completed"}"
            >
              ${isCompleted ? "&#10003; Done" : "&#10003;"}
            </button>
          </div>
        </div>
      </article>
    `;
  }

  function renderTutorials() {
    const items = getFilteredTutorials();
    const total = state.dataset.stats.total_tutorials;
    el.resultsCount.textContent = `Showing ${items.length} of ${total} tutorials`;
    el.tutorialsContainer.className = `tutorials-grid ${state.view === "list" ? "list-view" : ""}`;

    if (items.length === 0) {
      el.tutorialsContainer.innerHTML = "";
      el.emptyState.hidden = false;
    } else {
      el.emptyState.hidden = true;
      el.tutorialsContainer.innerHTML = items.map(renderCardHTML).join("");
    }
    renderActiveFilters();
  }

  function renderAll() {
    renderCategories();
    renderLanguages();
    renderTutorials();
    updateProgressUI();
  }

  function resetAllFilters() {
    state.search = "";
    state.category = null;
    state.languages.clear();
    state.format = "all";
    state.status = "all";
    el.searchInput.value = "";
    document.querySelectorAll("[data-format]").forEach((b) => b.classList.toggle("active", b.dataset.format === "all"));
    document.querySelectorAll("[data-status]").forEach((b) => b.classList.toggle("active", b.dataset.status === "all"));
    renderAll();
  }

  function openRandomModal() {
    const pool = getFilteredTutorials();
    const source = pool.length > 0 ? pool : state.dataset.tutorials;
    const pick = source[Math.floor(Math.random() * source.length)];
    el.randomModalBody.innerHTML = renderCardHTML(pick);
    el.openRandomLink.href = pick.url;
    el.randomModal.hidden = false;
  }

  function renderBarList(items, maxVal, colorClass = "") {
    return items
      .map((item) => {
        const pct = Math.max(4, Math.round((item.count / maxVal) * 100));
        return `
          <div class="bar-row">
            <span class="bar-label" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</span>
            <div class="bar-track"><div class="bar-fill ${colorClass}" style="width:${pct}%"></div></div>
            <span class="bar-num">${item.count}</span>
          </div>
        `;
      })
      .join("");
  }

  function openStatsModal() {
    const s = state.dataset.stats;
    const done = state.completed.size;
    const saved = state.bookmarks.size;
    const pct = s.total_tutorials ? Math.round((done / s.total_tutorials) * 100) : 0;

    const topLangs = state.dataset.languages.slice(0, 10);
    const topCats = [...state.dataset.categories].sort((a, b) => b.count - a.count).slice(0, 10);

    el.statsModalBody.innerHTML = `
      <div class="stats-grid">
        <div class="stat-box">
          <div class="stat-box-val">${done} / ${s.total_tutorials}</div>
          <div class="stat-box-lbl">Completed (${pct}%)</div>
        </div>
        <div class="stat-box">
          <div class="stat-box-val">${saved}</div>
          <div class="stat-box-lbl">Bookmarked</div>
        </div>
        <div class="stat-box">
          <div class="stat-box-val">${s.article_count}</div>
          <div class="stat-box-lbl">Written Guides</div>
        </div>
        <div class="stat-box">
          <div class="stat-box-val">${s.video_count}</div>
          <div class="stat-box-lbl">Video Tutorials</div>
        </div>
      </div>

      <div class="progress-bar-track" aria-label="Completion progress">
        <div class="progress-bar-fill" style="width:${pct}%"></div>
      </div>

      <div class="charts-two-col">
        <div class="chart-block">
          <h3>Top 10 Languages</h3>
          ${renderBarList(topLangs, topLangs[0]?.count || 1, "green")}
        </div>
        <div class="chart-block">
          <h3>Top 10 Categories</h3>
          ${renderBarList(topCats, topCats[0]?.count || 1)}
        </div>
      </div>
    `;
    el.statsModal.hidden = false;
  }

  function wireEvents() {
    el.themeToggle.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      applyTheme(current === "dark" ? "light" : "dark");
    });

    el.searchInput.addEventListener("input", (e) => {
      state.search = e.target.value;
      renderTutorials();
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement !== el.searchInput && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        el.searchInput.focus();
      } else if (e.key === "Escape") {
        el.randomModal.hidden = true;
        el.statsModal.hidden = true;
      }
    });

    el.categoryList.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-cat]");
      if (!btn) return;
      const slug = btn.dataset.cat;
      state.category = state.category === slug ? null : slug;
      renderAll();
    });

    el.clearCategoryBtn.addEventListener("click", () => {
      state.category = null;
      renderAll();
    });

    el.languageChips.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-lang]");
      if (!btn) return;
      const lang = btn.dataset.lang;
      if (state.languages.has(lang)) state.languages.delete(lang);
      else state.languages.add(lang);
      renderAll();
    });

    el.clearLangBtn.addEventListener("click", () => {
      state.languages.clear();
      renderAll();
    });

    el.toggleAllLangsBtn.addEventListener("click", () => {
      state.showAllLanguages = !state.showAllLanguages;
      renderLanguages();
    });

    document.querySelectorAll("[data-format]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.format = btn.dataset.format;
        document.querySelectorAll("[data-format]").forEach((b) => b.classList.toggle("active", b === btn));
        renderTutorials();
      });
    });

    document.querySelectorAll("[data-status]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.status = btn.dataset.status;
        document.querySelectorAll("[data-status]").forEach((b) => b.classList.toggle("active", b === btn));
        renderTutorials();
      });
    });

    document.querySelectorAll("[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.view = btn.dataset.view;
        document.querySelectorAll("[data-view]").forEach((b) => b.classList.toggle("active", b === btn));
        renderTutorials();
      });
    });

    el.sortSelect.addEventListener("change", (e) => {
      state.sort = e.target.value;
      renderTutorials();
    });

    el.resetAllBtn.addEventListener("click", resetAllFilters);
    el.emptyResetBtn.addEventListener("click", resetAllFilters);

    function handleCardInteraction(e) {
      const actionBtn = e.target.closest("[data-action]");
      if (actionBtn) {
        const { action, id } = actionBtn.dataset;
        if (action === "bookmark") {
          if (state.bookmarks.has(id)) state.bookmarks.delete(id);
          else state.bookmarks.add(id);
        } else if (action === "complete") {
          if (state.completed.has(id)) state.completed.delete(id);
          else state.completed.add(id);
        }
        saveProgress();
        renderTutorials();
        return;
      }

      const quickCat = e.target.closest("[data-quick-cat]");
      if (quickCat) {
        state.category = quickCat.dataset.quickCat;
        el.randomModal.hidden = true;
        renderAll();
        return;
      }

      const quickLang = e.target.closest("[data-quick-lang]");
      if (quickLang) {
        state.languages.add(quickLang.dataset.quickLang);
        el.randomModal.hidden = true;
        renderAll();
      }
    }

    el.tutorialsContainer.addEventListener("click", handleCardInteraction);
    el.randomModalBody.addEventListener("click", handleCardInteraction);

    el.randomBtn.addEventListener("click", openRandomModal);
    el.pickAnotherBtn.addEventListener("click", openRandomModal);
    el.statsBtn.addEventListener("click", openStatsModal);

    document.querySelectorAll(".modal-close").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.getElementById(btn.dataset.close).hidden = true;
      });
    });

    [el.randomModal, el.statsModal].forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.hidden = true;
      });
    });

    el.exportProgressBtn.addEventListener("click", () => {
      const data = JSON.stringify(
        {
          exported_at: new Date().toISOString(),
          bookmarks: [...state.bookmarks],
          completed: [...state.completed],
        },
        null,
        2
      );
      const blob = new Blob([data], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "build-your-own-x-progress.json";
      a.click();
      URL.revokeObjectURL(url);
    });

    el.importProgressInput.addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const parsed = JSON.parse(await file.text());
        if (Array.isArray(parsed.bookmarks)) state.bookmarks = new Set(parsed.bookmarks);
        if (Array.isArray(parsed.completed)) state.completed = new Set(parsed.completed);
        saveProgress();
        renderTutorials();
        openStatsModal();
      } catch {
        alert("Invalid progress JSON file.");
      }
      e.target.value = "";
    });

    el.resetProgressBtn.addEventListener("click", () => {
      if (!confirm("Reset all your bookmarks and completed tutorials?")) return;
      state.bookmarks.clear();
      state.completed.clear();
      saveProgress();
      renderTutorials();
      openStatsModal();
    });
  }

  async function init() {
    initTheme();
    loadProgress();
    wireEvents();

    try {
      const res = await fetch("data/tutorials.json");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.dataset = await res.json();
      el.statTotal.textContent = state.dataset.stats.total_tutorials;
      el.statCategories.textContent = state.dataset.stats.total_categories;
      el.statLanguages.textContent = state.dataset.stats.total_languages;
      el.statVideos.textContent = state.dataset.stats.video_count;
      renderAll();
    } catch (err) {
      el.resultsCount.textContent = "Failed to load tutorial dataset.";
      el.tutorialsContainer.innerHTML = `<div class="empty-state"><h3>Could not load data/tutorials.json</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  }

  init();
})();
