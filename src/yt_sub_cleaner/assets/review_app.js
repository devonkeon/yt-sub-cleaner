const I18N = {
  en: {
    appTitle: "YouTube Subscription Review",
    bulkDrop: (n) => `Unsubscribe all ${n} shown`,
    bulkKeep: (n) => `Keep all ${n} shown`,
    exportBtn: "Export to_unsubscribe.json",
    langBtn: "中文",
    searchPlaceholder: "Search channel or recent video...",
    allTopics: "All topics",
    sortDays: "Inactive days ↓",
    sortSubs: "Subscribers ↑",
    sortTitle: "Name A-Z",
    hintHtml: "Shortcuts: <code>J</code>/<code>K</code> next/prev, <code>D</code> toggle unsubscribe, <code>S</code> keep (saved in browser localStorage).",
    stats: (total, dropCount, days) => `${total} channels · ${dropCount} marked to unsubscribe (~${days} day${days === 1 ? "" : "s"} at 190/day)`,
    allTab: "All",
    buckets: {
      dead: "Dead / 404",
      stale_1y: "Inactive ≥1y",
      unwatched_active: "0 views (1y)",
      shorts_heavy: "Shorts-heavy",
      low_freq: "6–12m idle",
      active_other: "Active / Other",
      keep_likely: "Watched often",
    },
    deadBadge: "Closed / 404",
    daysIdle: (d) => `${d}d since upload`,
    noRecentBadge: "No recent videos",
    subsLabel: (n) => `${n.toLocaleString()} subs`,
    watchedLabel: (n) => `${n} watched (1y)`,
    noRecentRow: "(No recent public videos)",
    btnDrop: "Unsubscribe",
    btnKeep: "Keep",
    btnKeepActive: "✓ Keep",
    loadMore: (shown, total) => `Load more (${shown} / ${total} shown)`,
    empty: "No channels match the current filter.",
  },
  zh: {
    appTitle: "YouTube 订阅清理看板",
    bulkDrop: (n) => `当前筛选全标退订 (${n})`,
    bulkKeep: (n) => `当前筛选全标保留 (${n})`,
    exportBtn: "导出 to_unsubscribe.json",
    langBtn: "EN",
    searchPlaceholder: "搜索频道名 / 视频标题...",
    allTopics: "全部主题",
    sortDays: "按停更天数 ↓",
    sortSubs: "按订阅数 ↑",
    sortTitle: "按名称 A-Z",
    hintHtml: "快捷键：<code>J</code>/<code>K</code> 下一条/上一条，<code>D</code> 切换退订，<code>S</code> 标为保留（自动保存在浏览器本地）。",
    stats: (total, dropCount, days) => `共 ${total} 个订阅 · 已标记退订 ${dropCount} 个（按 190/天约需 ${days} 天）`,
    allTab: "全部",
    buckets: {
      dead: "死号/404",
      stale_1y: "停更≥1年",
      unwatched_active: "1年0观看",
      shorts_heavy: "Shorts刷屏",
      low_freq: "半年~1年未更",
      active_other: "活跃/其他",
      keep_likely: "常看保底",
    },
    deadBadge: "已注销/404",
    daysIdle: (d) => `${d}天未更`,
    noRecentBadge: "无近期视频",
    subsLabel: (n) => `${n.toLocaleString()} 订阅`,
    watchedLabel: (n) => `近1年看${n}次`,
    noRecentRow: "（无最近公开视频记录）",
    btnDrop: "退订",
    btnKeep: "保留",
    btnKeepActive: "✓ 保留",
    loadMore: (shown, total) => `加载更多（当前已显示 ${shown} / ${total} 条）`,
    empty: "当前筛选条件下没有匹配频道。",
  },
};

const STORAGE_KEY = "yt_sub_cleaner_drops_v1";
const LANG_KEY = "yt_sub_cleaner_lang_v1";
const ALLOWED_AVATAR_HOSTS = new Set(["yt3.ggpht.com", "yt3.googleusercontent.com"]);

function storageGet(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function storageSet(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Ignore storage errors in restricted browser contexts.
  }
}

const VALID_SIDS = new Set(SUBS.map((s) => s.subscription_id));

function loadSavedDrops() {
  try {
    const raw = JSON.parse(storageGet(STORAGE_KEY) || "[]");
    return Array.isArray(raw) ? raw.filter((sid) => VALID_SIDS.has(sid)) : [];
  } catch {
    return [];
  }
}

let lang = storageGet(LANG_KEY) || (typeof DEFAULT_LANG === "string" ? DEFAULT_LANG : "en");
if (!I18N[lang]) lang = "en";

let drops = new Set(loadSavedDrops());
let activeBucket = "all";
let focusIdx = 0;
let currentItems = [];
let renderLimit = 300;
let bucketCounts = {};

function t() {
  return I18N[lang];
}

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[c]));
}

function safeAvatarUrl(url) {
  const s = String(url || "");
  if (s.startsWith("data:image/svg+xml")) {
    return s;
  }
  try {
    const parsed = new URL(s);
    if (parsed.protocol === "https:" && ALLOWED_AVATAR_HOSTS.has(parsed.hostname)) {
      return s;
    }
  } catch {
    return "";
  }
  return "";
}

function saveDrops() {
  storageSet(STORAGE_KEY, JSON.stringify([...drops]));
  updateStats();
}

function updateStats() {
  const estDays = Math.ceil(drops.size / 190) || 0;
  document.getElementById("stats").textContent = t().stats(SUBS.length, drops.size, estDays);
}

function updateBulkLabels() {
  const dict = t();
  document.getElementById("btn-bulk-drop").textContent = dict.bulkDrop(currentItems.length);
  document.getElementById("btn-bulk-keep").textContent = dict.bulkKeep(currentItems.length);
}

function applyChromeLanguage() {
  const dict = t();
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  document.getElementById("app-title").textContent = dict.appTitle;
  document.getElementById("btn-export").textContent = dict.exportBtn;
  document.getElementById("btn-lang").textContent = dict.langBtn;
  document.getElementById("search").placeholder = dict.searchPlaceholder;
  document.getElementById("hint").innerHTML = dict.hintHtml;

  const topicSel = document.getElementById("topic");
  if (topicSel.options.length > 0) {
    topicSel.options[0].textContent = dict.allTopics;
  }
  const sortSel = document.getElementById("sort");
  sortSel.options[0].textContent = dict.sortDays;
  sortSel.options[1].textContent = dict.sortSubs;
  sortSel.options[2].textContent = dict.sortTitle;
  renderTabs();
  updateStats();
}

function renderTabs() {
  const dict = t();
  const tabsEl = document.getElementById("tabs");
  tabsEl.innerHTML = "";
  const keys = ["all", "dead", "stale_1y", "unwatched_active", "shorts_heavy", "low_freq", "active_other", "keep_likely"];
  for (const k of keys) {
    if (k !== "all" && !bucketCounts[k]) continue;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "tab" + (k === activeBucket ? " active" : "");
    btn.dataset.bucket = k;
    const label = k === "all" ? dict.allTab : (dict.buckets[k] || k);
    btn.textContent = `${label} (${bucketCounts[k] || 0})`;
    tabsEl.appendChild(btn);
  }
}

function initFilters() {
  bucketCounts = { all: SUBS.length };
  const topics = new Set();
  for (const s of SUBS) {
    bucketCounts[s.bucket] = (bucketCounts[s.bucket] || 0) + 1;
    for (const tp of s.topics || []) topics.add(tp);
  }
  const topicSel = document.getElementById("topic");
  [...topics].sort().forEach((tp) => {
    const opt = document.createElement("option");
    opt.value = tp;
    opt.textContent = tp;
    topicSel.appendChild(opt);
  });
  applyChromeLanguage();
}

function getFiltered() {
  const q = document.getElementById("search").value.trim().toLowerCase();
  const topic = document.getElementById("topic").value;
  const sort = document.getElementById("sort").value;
  const items = SUBS.filter((s) => {
    if (activeBucket !== "all" && s.bucket !== activeBucket) return false;
    if (topic && !(s.topics || []).includes(topic)) return false;
    if (q) {
      const hay = (
        (s.title || "") + " " +
        (s.description || "") + " " +
        (s.recent_videos || []).map((v) => v.title || "").join(" ")
      ).toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  items.sort((a, b) => {
    if (sort === "days_desc") return (b.days_since_last ?? 99999) - (a.days_since_last ?? 99999);
    if (sort === "subs_asc") return (a.subscriber_count || 0) - (b.subscriber_count || 0);
    return (a.title || "").localeCompare(b.title || "");
  });
  return items;
}

function toggleDrop(sid, force) {
  const next = force !== undefined ? force : !drops.has(sid);
  if (next) drops.add(sid);
  else drops.delete(sid);
  saveDrops();
  render();
}

function bulkMark(markDrop) {
  for (const s of currentItems) {
    if (markDrop) drops.add(s.subscription_id);
    else drops.delete(s.subscription_id);
  }
  saveDrops();
  render();
}

function exportList() {
  const list = SUBS.filter((s) => drops.has(s.subscription_id)).map((s) => ({
    subscription_id: s.subscription_id,
    channel_id: s.channel_id,
    title: s.title,
    bucket: s.bucket,
  }));
  const blob = new Blob([JSON.stringify(list, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "to_unsubscribe.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function scrollFocusedIntoView() {
  const el = document.querySelector(".card.focused");
  if (el) {
    el.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
}

function render() {
  const dict = t();
  currentItems = getFiltered();
  updateBulkLabels();
  if (focusIdx >= currentItems.length) {
    focusIdx = Math.max(0, currentItems.length - 1);
  }
  if (focusIdx >= renderLimit) {
    renderLimit = focusIdx + 50;
  }
  const listEl = document.getElementById("list");
  if (currentItems.length === 0) {
    listEl.innerHTML = `<div class="empty-state">${esc(dict.empty)}</div>`;
    return;
  }
  listEl.innerHTML = currentItems.slice(0, renderLimit).map((s, idx) => {
    const sid = s.subscription_id;
    const isDrop = drops.has(sid);
    const daysTxt = s.rss_status === "dead_404"
      ? dict.deadBadge
      : (s.days_since_last != null ? dict.daysIdle(s.days_since_last) : dict.noRecentBadge);
    const watchTxt = s.watched_365d != null ? dict.watchedLabel(s.watched_365d) : "";
    const vids = (s.recent_videos || []).slice(0, 4).map((v) => (
      `<div>· [${esc(v.published)}] ${esc(v.title)}</div>`
    )).join("");
    const avatarSrc = safeAvatarUrl(s.thumb);
    const avatarHtml = avatarSrc
      ? `<img class="avatar" src="${esc(avatarSrc)}" alt="" loading="lazy" />`
      : `<div class="avatar"></div>`;
    const channelHref = `https://www.youtube.com/channel/${encodeURIComponent(s.channel_id || "")}`;

    return `<div class="card ${isDrop ? "drop" : ""} ${idx === focusIdx ? "focused" : ""}" data-idx="${idx}" data-sid="${esc(sid)}">
      ${avatarHtml}
      <div>
        <div class="title-row">
          <a href="${esc(channelHref)}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a>
          <span class="badge ${s.bucket === "dead" ? "dead" : ((s.days_since_last || 0) >= 365 ? "warn" : "")}">${esc(daysTxt)}</span>
          <span class="badge">${esc(dict.subsLabel(s.subscriber_count || 0))}</span>
          ${watchTxt ? `<span class="badge">${esc(watchTxt)}</span>` : ""}
          ${(s.topics || []).slice(0, 2).map((tp) => `<span class="badge topic">${esc(tp)}</span>`).join("")}
        </div>
        <div class="desc">${esc(s.description)}</div>
        <div class="videos">${vids || `<div>${esc(dict.noRecentRow)}</div>`}</div>
      </div>
      <div class="actions">
        <button type="button" class="btn-drop ${isDrop ? "active" : ""}" data-action="drop" data-sid="${esc(sid)}">${esc(dict.btnDrop)}</button>
        <button type="button" class="btn-keep ${!isDrop ? "active" : ""}" data-action="keep" data-sid="${esc(sid)}">${esc(isDrop ? dict.btnKeep : dict.btnKeepActive)}</button>
      </div>
    </div>`;
  }).join("") + (
    currentItems.length > renderLimit
      ? `<div class="load-more-wrap"><button type="button" class="secondary" data-load-more="1">${esc(dict.loadMore(renderLimit, currentItems.length))}</button></div>`
      : ""
  );
}

document.getElementById("tabs").addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-bucket]");
  if (!btn) return;
  activeBucket = btn.dataset.bucket;
  focusIdx = 0;
  renderLimit = 300;
  renderTabs();
  render();
});

document.getElementById("list").addEventListener("click", (e) => {
  const moreBtn = e.target.closest("button[data-load-more]");
  if (moreBtn) {
    renderLimit += 300;
    render();
    return;
  }
  const actionBtn = e.target.closest("button[data-action]");
  if (actionBtn) {
    e.stopPropagation();
    const sid = actionBtn.dataset.sid;
    if (sid) {
      toggleDrop(sid, actionBtn.dataset.action === "drop");
    }
    return;
  }
  const card = e.target.closest(".card[data-idx]");
  if (card && !e.target.closest("a")) {
    focusIdx = Number(card.dataset.idx) || 0;
    render();
  }
});

document.getElementById("btn-bulk-drop").addEventListener("click", () => bulkMark(true));
document.getElementById("btn-bulk-keep").addEventListener("click", () => bulkMark(false));
document.getElementById("btn-export").addEventListener("click", exportList);
document.getElementById("btn-lang").addEventListener("click", () => {
  lang = lang === "en" ? "zh" : "en";
  storageSet(LANG_KEY, lang);
  applyChromeLanguage();
  render();
});
document.getElementById("search").addEventListener("input", () => { focusIdx = 0; render(); });
document.getElementById("topic").addEventListener("change", () => { focusIdx = 0; render(); });
document.getElementById("sort").addEventListener("change", () => { focusIdx = 0; render(); });

document.addEventListener("keydown", (e) => {
  if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName)) return;
  if (e.key === "j" || e.key === "J") {
    focusIdx = Math.min(currentItems.length - 1, focusIdx + 1);
    render();
    scrollFocusedIntoView();
  } else if (e.key === "k" || e.key === "K") {
    focusIdx = Math.max(0, focusIdx - 1);
    render();
    scrollFocusedIntoView();
  } else if ((e.key === "d" || e.key === "D") && currentItems[focusIdx]) {
    toggleDrop(currentItems[focusIdx].subscription_id);
    scrollFocusedIntoView();
  } else if ((e.key === "s" || e.key === "S") && currentItems[focusIdx]) {
    toggleDrop(currentItems[focusIdx].subscription_id, false);
    scrollFocusedIntoView();
  }
});

initFilters();
render();
