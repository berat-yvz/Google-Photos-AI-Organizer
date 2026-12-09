const I18N = {
  tr: {
    locale: "tr",
    header_title: "Albüm Planı",
    meta_plan: "Plan",
    meta_created: "Oluşturulma",
    meta_mode_dry: "Önizleme · İndirip uygulayabilirsiniz",
    meta_mode_serve: "Canlı Önizleme · Değişiklikler doğrudan kaydedilir",
    sidebar_toggle: "Albümler",
    sidebar_title: "Albümler",
    group_word: "grup",
    undo: "Geri Al",
    undo_toast: "Son işlem geri alındı",
    theme_light: "Açık Tema",
    theme_dark: "Koyu Tema",
    save_server: "Planı Doğrudan Kaydet",
    saving_server: "Kaydediliyor...",
    saved_server_toast: "Değişiklikler plan.json ve veritabanına kaydedildi",
    save_server_err: "Kaydetme hatası: ",
    export_btn: "Güncel plan.json İndir",
    exported_toast: "Güncel plan.json indirildi",
    search_placeholder: "Albüm adı, görsel özeti, dosya adı, konum, neden veya media_key ara...",
    sort_count_desc: "Grup: En Çok Fotoğraf",
    sort_title_asc: "Grup: Albüm Adı (A–Z)",
    sort_sim_asc: "Kartlar: Düşük Benzerlik Önce",
    sort_sim_desc: "Kartlar: Yüksek Benzerlik Önce",
    density_compact: "Kompakt (155px)",
    density_standard: "Standart (205px)",
    density_large: "Büyük (265px)",
    collapse_all: "Tümünü Daralt",
    expand_all: "Tümünü Genişlet",
    toggle_modified: "Sadece Düzenlenenler",
    toggle_excluded: "Sadece Çıkarılanlar",
    toggle_low_sim: "Sınırda / Düşük Benzerlik",
    toggle_judge: "LLM Hakem Onaylı",
    reset_filters: "Filtreleri Sıfırla",
    sidebar_search_placeholder: "Albüm ara...",
    copy_key: "Kopyala",
    copied_toast: "Media Key panoya kopyalandı",
    status_btn: "Sistem Durumu",
    jobs_btn: "İşlemler",
    jobs_modal_title: "İşlemler",
    jobs_ready: "Hazır",
    jobs_running: "Çalışıyor",
    jobs_succeeded: "Tamamlandı",
    jobs_failed: "Hata",
    jobs_cancelled: "Durduruldu",
    jobs_cancel: "Durdur",
    jobs_scan_title: "Kütüphaneyi Tara",
    jobs_scan_desc: "Yeni fotoğrafları tarar ve önbelleğe alır.",
    jobs_scan_limit: "Limit",
    jobs_scan_all: "Tümü",
    jobs_scan_resume: "Kaldığı yerden",
    jobs_scan_run: "Tara",
    jobs_analyze_title: "Görselleri Analiz Et",
    jobs_analyze_desc: "Ön filtreler ve yapay zeka ile fotoğrafları inceler.",
    jobs_analyze_run: "Analiz Et",
    jobs_plan_title: "Plan Oluştur",
    jobs_plan_desc: "Fotoğrafları kümeler ve taslak albüm planı hazırlar.",
    jobs_plan_cached: "Yalnızca önbellek",
    jobs_plan_run: "Plan Oluştur",
    jobs_execute_title: "Google Fotoğraflar'a Uygula",
    jobs_execute_desc: "Onaylanan planı gerçek hesabınızdaki albümlere yazar.",
    jobs_execute_confirm: "Gerçek hesabıma uygula",
    jobs_execute_run: "Uygula",
    jobs_maint_label: "Bakım ve Yardımcı Araçlar",
    jobs_sync_btn: "Albümleri Senkronize Et",
    jobs_doctor_btn: "Sistem Kontrolü",
    jobs_estimate_btn: "Maliyet Tahmini",
    jobs_backfill_btn: "Metaveri Tamamla",
    jobs_geo_btn: "Konum Zenginleştir",
    jobs_cleanup_btn: "Önbellek Temizle",
    jobs_log_title: "Canlı Çıktı",
    jobs_log_empty: "Henüz çalıştırılmış bir işlem yok. Başlamak için yukarıdaki adımlardan birini seçin.",
    jobs_started_toast: "İşlem başlatıldı: ",
    jobs_plan_reloading: "Plan tamamlandı, ekran yenileniyor...",
    shortcuts_title: "Klavye Kısayolları",
    shortcuts_items: [
      "/ : Arama kutusuna odaklan",
      "← / → : Lightbox içinde önceki/sonraki kare",
      "Boşluk (Space) : Lightbox'ta seçili kareyi plana ekle/çıkar",
      "Ctrl+Z : Son düzenlemeyi geri al",
      "Shift+Tık (Seç kutusu) : Aralık seçimi (toplu taşıma)",
      "? : Kısayollar penceresini aç / kapat",
      "ESC : Açık pencereyi kapat veya seçimi temizle"
    ],
    avg_sim_label: "ort.",
    all_archetypes: "Tüm Arketipler",
    empty_state: "Filtrelere uyan öğe bulunamadı.",
    unassigned_group_title: "İncelemeye Ayrılan Kareler",
    skip_group_title: "Atlanan Kareler",
    expand_group: "Grubu Genişlet",
    collapse_group: "Grubu Daralt",
    selected_ratio: "seçili",
    item_unit: "öğe",
    rename_title: "Başlığı Düzenle",
    rename_toast: "Albüm başlığı \"{title}\" olarak güncellendi",
    rename_reason: "Önizlemede albüm başlığı düzenlendi",
    move_group_placeholder: "Grubu Taşı...",
    moved_group_toast: "{count} öğe \"{title}\" albümüne taşındı",
    select_all: "Tümünü Seç",
    clear_all: "Tümünü Kaldır",
    no_preview: "Önizleme yok",
    edited_badge: "Düzenlendi",
    change_album_placeholder: "Albüm değiştir...",
    assign_album_placeholder: "Albüme ata...",
    moved_card_toast: "Kare \"{title}\" albümüne taşındı",
    include_label: "Ekle",
    open_external: "Aç ↗",
    show_more: "Daha fazla göster (+{step}) — kalan {rem}",
    show_all: "Tümünü Göster ({total})",
    new_album_opt: "+ Yeni albüm oluştur...",
    prefix_existing: "[Mevcut] ",
    prefix_noise: "[Gürültü] ",
    prefix_new: "[Yeni] ",
    prompt_new_title: "Yeni albüm adını girin (tarih, ay veya yıl içermemeli):",
    date_warning: "Uyarı: Başlık tarih, ay veya yıl içeriyor olabilir. Uygulama sırasında tarih filtresi bu adı reddedebilir.",
    manual_assigned_reason: "Önizlemede manuel atandı",
    excluded_reason: "Önizlemede çıkarıldı",
    stats_total: "Toplam",
    stats_writable: "Yazılacak",
    stats_excluded: "Çıkarılan",
    stats_review: "İnceleme",
    stats_edited: "Düzenlenen",
    lb_prev: "← Önceki",
    lb_next: "Sonraki →",
    lb_close: "Kapat (ESC)",
    lb_target_album: "Hedef Albüm",
    lb_status_archetype: "Durum / Arketip",
    lb_visual_summary: "Görsel Özeti",
    lb_file_location: "Dosya / Konum",
    lb_reason: "Neden",
    lb_media_key: "Media Key",
    lb_include_space: "Plana Dahil Et (Boşluk)",
    lb_shortcuts: "Kısayollar: ← / → Gezinme · Boşluk Ekle/Çıkar · ESC Kapat",
    lb_open_gphotos: "Google Fotoğraflar'da Aç ↗",
    lb_assigned_toast: "Kare \"{title}\" albümüne atandı",
    included_toast: "Kare plana dahil edildi",
    excluded_toast: "Kare plandan çıkarıldı",
    scroll_top: "↑ Yukarı",
    card_select_label: "Seç",
    card_select_hint: "Toplu işlem için seç (Shift+Tık ile aralık seç)",
    multi_selected_count: "{count} kare seçili",
    multi_move_placeholder: "Seçilenleri Taşı...",
    multi_include: "Dahil Et",
    multi_exclude: "Çıkar",
    multi_clear: "Seçimi Temizle",
    multi_moved_toast: "{count} seçili kare \"{title}\" albümüne taşındı",
    multi_included_toast: "{count} kare plana dahil edildi",
    multi_excluded_toast: "{count} kare plandan çıkarıldı",
    type_labels: {
      add_to_existing: "Mevcut Albüme Ekle",
      create_and_add: "Yeni Albüm",
      noise_album: "Gürültü / Yardımcı",
      unassigned_review: "İnceleme Bekleyen",
      skip: "Atlanan"
    },
    filter_base_labels: {
      all: "Tümü",
      add_to_existing: "Mevcut Albüm",
      create_and_add: "Yeni Albüm",
      noise_album: "Gürültü",
      unassigned_review: "İnceleme",
      skip: "Atlanan"
    },
    archetype_labels: {
      travel_destination: "Gezi",
      event_celebration: "Etkinlik",
      people_pets: "Kişiler",
      ongoing_theme: "Tema"
    }
  },
  en: {
    locale: "en",
    header_title: "Album Plan",
    meta_plan: "Plan",
    meta_created: "Generated",
    meta_mode_dry: "Preview · Review and download",
    meta_mode_serve: "Live Preview · Save changes directly",
    sidebar_toggle: "Albums",
    sidebar_title: "Albums",
    group_word: "groups",
    undo: "Undo",
    undo_toast: "Last action undone",
    theme_light: "Light Theme",
    theme_dark: "Dark Theme",
    save_server: "Save Plan Directly",
    saving_server: "Saving...",
    saved_server_toast: "Changes saved to plan.json and database",
    save_server_err: "Save failed: ",
    export_btn: "Download Updated plan.json",
    exported_toast: "Downloaded updated plan.json",
    search_placeholder: "Search album title, summary, filename, location, reason, or media_key...",
    sort_count_desc: "Groups: Most Photos",
    sort_title_asc: "Groups: Title (A–Z)",
    sort_sim_asc: "Cards: Lowest Similarity First",
    sort_sim_desc: "Cards: Highest Similarity First",
    density_compact: "Compact (155px)",
    density_standard: "Standard (205px)",
    density_large: "Large (265px)",
    collapse_all: "Collapse All",
    expand_all: "Expand All",
    toggle_modified: "Edited Only",
    toggle_excluded: "Excluded Only",
    toggle_low_sim: "Borderline / Low Sim",
    toggle_judge: "Judge Approved",
    reset_filters: "Reset Filters",
    sidebar_search_placeholder: "Filter albums...",
    copy_key: "Copy",
    copied_toast: "Media Key copied to clipboard",
    status_btn: "System Status",
    jobs_btn: "Actions",
    jobs_modal_title: "Actions",
    jobs_ready: "Ready",
    jobs_running: "Running",
    jobs_succeeded: "Completed",
    jobs_failed: "Failed",
    jobs_cancelled: "Stopped",
    jobs_cancel: "Stop",
    jobs_scan_title: "Scan Library",
    jobs_scan_desc: "Scans new photos and caches thumbnails.",
    jobs_scan_limit: "Limit",
    jobs_scan_all: "All",
    jobs_scan_resume: "Resume",
    jobs_scan_run: "Scan",
    jobs_analyze_title: "Analyze Photos",
    jobs_analyze_desc: "Runs local prefilters and AI vision analysis.",
    jobs_analyze_run: "Analyze",
    jobs_plan_title: "Build Plan",
    jobs_plan_desc: "Clusters photos and prepares a dry-run album plan.",
    jobs_plan_cached: "Cached only",
    jobs_plan_run: "Build Plan",
    jobs_execute_title: "Apply to Google Photos",
    jobs_execute_desc: "Writes the approved plan into your Google Photos albums.",
    jobs_execute_confirm: "Apply to my live account",
    jobs_execute_run: "Apply",
    jobs_maint_label: "Maintenance & Utilities",
    jobs_sync_btn: "Sync Albums",
    jobs_doctor_btn: "System Check",
    jobs_estimate_btn: "Cost Estimate",
    jobs_backfill_btn: "Backfill Metadata",
    jobs_geo_btn: "Geo-Enrich",
    jobs_cleanup_btn: "Clean Cache",
    jobs_log_title: "Live Output",
    jobs_log_empty: "No job has run yet. Pick a step above to start.",
    jobs_started_toast: "Job started: ",
    jobs_plan_reloading: "Plan completed, reloading view...",
    shortcuts_title: "Keyboard Shortcuts",
    shortcuts_items: [
      "/ : Focus search box",
      "← / → : Previous / next photo in Lightbox",
      "Space : Toggle include/exclude in Lightbox",
      "Ctrl+Z : Undo last edit",
      "Shift+Click (Select checkbox) : Range select for bulk move",
      "? : Toggle shortcuts help",
      "ESC : Close dialog or clear selection"
    ],
    avg_sim_label: "avg.",
    all_archetypes: "All Archetypes",
    empty_state: "No items match the current filters.",
    unassigned_group_title: "Items Held for Review",
    skip_group_title: "Skipped Items",
    expand_group: "Expand Group",
    collapse_group: "Collapse Group",
    selected_ratio: "selected",
    item_unit: "items",
    rename_title: "Rename Album",
    rename_toast: "Album title updated to \"{title}\"",
    rename_reason: "Album title edited in preview",
    move_group_placeholder: "Move Group...",
    moved_group_toast: "Moved {count} items to \"{title}\"",
    select_all: "Select All",
    clear_all: "Deselect All",
    no_preview: "No preview",
    edited_badge: "Edited",
    change_album_placeholder: "Change album...",
    assign_album_placeholder: "Assign album...",
    moved_card_toast: "Moved item to \"{title}\"",
    include_label: "Include",
    open_external: "Open ↗",
    show_more: "Show more (+{step}) — {rem} left",
    show_all: "Show All ({total})",
    new_album_opt: "+ Create new album...",
    prefix_existing: "[Existing] ",
    prefix_noise: "[Noise] ",
    prefix_new: "[New] ",
    prompt_new_title: "Enter new album title (must not include dates, months, or years):",
    date_warning: "Warning: Title may contain a date, month, or year. The safety filter may reject it during apply.",
    manual_assigned_reason: "Manually assigned in preview",
    excluded_reason: "Excluded in preview",
    stats_total: "Total",
    stats_writable: "Will Write",
    stats_excluded: "Excluded",
    stats_review: "Review",
    stats_edited: "Edited",
    lb_prev: "← Prev",
    lb_next: "Next →",
    lb_close: "Close (ESC)",
    lb_target_album: "Target Album",
    lb_status_archetype: "Status / Archetype",
    lb_visual_summary: "Visual Summary",
    lb_file_location: "File / Location",
    lb_reason: "Reason",
    lb_media_key: "Media Key",
    lb_include_space: "Include in Plan (Space)",
    lb_shortcuts: "Shortcuts: ← / → Navigate · Space Toggle · ESC Close",
    lb_open_gphotos: "Open in Google Photos ↗",
    lb_assigned_toast: "Assigned item to \"{title}\"",
    included_toast: "Included in plan",
    excluded_toast: "Excluded from plan",
    scroll_top: "↑ Top",
    card_select_label: "Select",
    card_select_hint: "Select for batch action (Shift+Click for range)",
    multi_selected_count: "{count} selected",
    multi_move_placeholder: "Move Selected...",
    multi_include: "Include Selected",
    multi_exclude: "Exclude Selected",
    multi_clear: "Clear Selection",
    multi_moved_toast: "Moved {count} selected items to \"{title}\"",
    multi_included_toast: "Included {count} items",
    multi_excluded_toast: "Excluded {count} items",
    type_labels: {
      add_to_existing: "Add to Existing",
      create_and_add: "New Album",
      noise_album: "Noise / Utility",
      unassigned_review: "Pending Review",
      skip: "Skipped"
    },
    filter_base_labels: {
      all: "All",
      add_to_existing: "Existing",
      create_and_add: "New Album",
      noise_album: "Noise",
      unassigned_review: "Review",
      skip: "Skipped"
    },
    archetype_labels: {
      travel_destination: "Travel",
      event_celebration: "Events",
      people_pets: "People",
      ongoing_theme: "Theme"
    }
  }
};

const T = I18N[UI_LANG === "en" ? "en" : "tr"];
const TYPE_LABELS = T.type_labels;
const FILTER_BASE_LABELS = T.filter_base_labels;
const ARCHETYPE_LABELS = T.archetype_labels;

function fmt(template, vars) {
  let out = String(template || "");
  for (const [k, v] of Object.entries(vars || {})) {
    out = out.replaceAll(`{${k}}`, String(v));
  }
  return out;
}

document.getElementById("meta-run-id").textContent = PLAN_META.plan_run_id;
document.getElementById("meta-gen-at").textContent = PLAN_META.generated_at;

(function applyStaticI18n() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n;
    if (T[key]) el.textContent = T[key];
  });
  document.getElementById("meta-mode-note").textContent = SERVE_MODE ? T.meta_mode_serve : T.meta_mode_dry;
  document.getElementById("sidebar-toggle").textContent = T.sidebar_toggle;
  document.getElementById("sidebar-title").textContent = T.sidebar_title;
  document.getElementById("search-input").placeholder = T.search_placeholder;
  document.getElementById("collapse-all-btn").textContent = T.collapse_all;
  document.getElementById("expand-all-btn").textContent = T.expand_all;
  document.getElementById("toggle-modified").textContent = T.toggle_modified;
  document.getElementById("toggle-excluded").textContent = T.toggle_excluded;
  document.getElementById("toggle-low-sim").textContent = T.toggle_low_sim;
  document.getElementById("toggle-judge").textContent = T.toggle_judge;
  const resetBtn = document.getElementById("reset-filters-btn");
  if (resetBtn) resetBtn.textContent = T.reset_filters;
  const sbSearch = document.getElementById("sidebar-search");
  if (sbSearch) sbSearch.placeholder = T.sidebar_search_placeholder;
  document.getElementById("shortcuts-title").textContent = T.shortcuts_title;
  const scList = document.getElementById("shortcuts-list");
  if (scList) {
    scList.textContent = "";
    for (const line of T.shortcuts_items) {
      const li = document.createElement("li");
      li.textContent = line;
      scList.appendChild(li);
    }
  }
  const jobsBtn = document.getElementById("jobs-btn");
  if (SERVE_MODE && jobsBtn) {
    jobsBtn.style.display = "inline-block";
    jobsBtn.textContent = T.jobs_btn;
  }
  const jobsTitle = document.getElementById("jobs-modal-title");
  if (jobsTitle) {
    jobsTitle.textContent = T.jobs_modal_title;
    document.getElementById("jobs-close").textContent = T.lb_close;
    document.getElementById("jobs-cancel-btn").textContent = T.jobs_cancel;
    document.getElementById("job-scan-title").textContent = T.jobs_scan_title;
    document.getElementById("job-scan-desc").textContent = T.jobs_scan_desc;
    document.getElementById("job-scan-limit-label").textContent = T.jobs_scan_limit;
    document.getElementById("job-scan-resume-label").textContent = T.jobs_scan_resume;
    document.getElementById("job-run-scan").textContent = T.jobs_scan_run;
    document.getElementById("job-analyze-title").textContent = T.jobs_analyze_title;
    document.getElementById("job-analyze-desc").textContent = T.jobs_analyze_desc;
    document.getElementById("job-run-analyze").textContent = T.jobs_analyze_run;
    document.getElementById("job-plan-title").textContent = T.jobs_plan_title;
    document.getElementById("job-plan-desc").textContent = T.jobs_plan_desc;
    document.getElementById("job-plan-cached-label").textContent = T.jobs_plan_cached;
    document.getElementById("job-run-plan").textContent = T.jobs_plan_run;
    document.getElementById("job-execute-title").textContent = T.jobs_execute_title;
    document.getElementById("job-execute-desc").textContent = T.jobs_execute_desc;
    document.getElementById("job-execute-confirm-label").textContent = T.jobs_execute_confirm;
    document.getElementById("job-run-execute").textContent = T.jobs_execute_run;
    document.getElementById("jobs-maint-label").textContent = T.jobs_maint_label;
    document.getElementById("job-run-sync").textContent = T.jobs_sync_btn;
    document.getElementById("job-run-doctor").textContent = T.jobs_doctor_btn;
    document.getElementById("job-run-estimate").textContent = T.jobs_estimate_btn;
    document.getElementById("job-run-backfill").textContent = T.jobs_backfill_btn;
    document.getElementById("job-run-geo").textContent = T.jobs_geo_btn;
    document.getElementById("job-run-cleanup").textContent = T.jobs_cleanup_btn;
    document.getElementById("jobs-log-title").textContent = T.jobs_log_title;
  }
  const statusBtn = document.getElementById("status-btn");
  if (SERVE_MODE && statusBtn) {
    statusBtn.style.display = "inline-block";
    statusBtn.textContent = T.status_btn;
  }
  document.getElementById("export-btn").textContent = T.export_btn;
  document.getElementById("lb-prev").textContent = T.lb_prev;
  document.getElementById("lb-next").textContent = T.lb_next;
  document.getElementById("lb-close").textContent = T.lb_close;
  document.getElementById("lb-shortcuts-hint").textContent = T.lb_shortcuts;
  document.getElementById("lb-link").textContent = T.lb_open_gphotos;
  document.getElementById("scroll-top-btn").textContent = T.scroll_top;
  document.getElementById("multi-include-btn").textContent = T.multi_include;
  document.getElementById("multi-exclude-btn").textContent = T.multi_exclude;
  document.getElementById("multi-clear-btn").textContent = T.multi_clear;

  const sortSel = document.getElementById("sort-select");
  sortSel.options[0].textContent = T.sort_count_desc;
  sortSel.options[1].textContent = T.sort_title_asc;
  sortSel.options[2].textContent = T.sort_sim_asc;
  sortSel.options[3].textContent = T.sort_sim_desc;

  const densSel = document.getElementById("density-select");
  densSel.options[0].textContent = T.density_compact;
  densSel.options[1].textContent = T.density_standard;
  densSel.options[2].textContent = T.density_large;

  document.querySelectorAll("#archetype-buttons button[data-archetype]").forEach((btn) => {
    const ak = btn.dataset.archetype;
    btn.textContent = ak === "all" ? T.all_archetypes : (ARCHETYPE_LABELS[ak] || ak);
  });

  const saveBtn = document.getElementById("save-server-btn");
  if (SERVE_MODE && saveBtn) {
    saveBtn.style.display = "inline-block";
    saveBtn.textContent = T.save_server;
  }
})();

const PAGE_SIZE = 48;
let activeFilter = "all";
let activeArchetype = "all";
let onlyModified = false;
let onlyExcluded = false;
let onlyLowSim = false;
let onlyJudgeApproved = false;
let sortMode = "count_desc";
let searchQuery = "";
let sidebarQuery = "";
let activeGroupKey = "";
let hasUnsavedChanges = false;
const collapsedGroups = new Set();
const groupVisibleLimits = new Map();
const undoStack = [];
const selectedKeys = new Set();
let renderedCardOrder = [];
let lastSelectedIdx = null;
let lastRenderedGroups = [];
let lbGroupItems = [];
let lbIndex = -1;

const DATE_WARNING_RE = /\b(?:199\d|20[0-3]\d|ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık|january|february|march|april|may|june|july|august|september|october|november|december)\b/i;

function isWritableType(t) {
  return t === "add_to_existing" || t === "create_and_add" || t === "noise_album";
}

function showToast(msg) {
  const box = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => { el.remove(); }, 2600);
}

function updateUndoButton() {
  const btn = document.getElementById("undo-btn");
  btn.disabled = undoStack.length === 0;
  btn.textContent = undoStack.length > 0 ? `${T.undo} (${undoStack.length})` : T.undo;
}

function pushUndoSnapshot() {
  const snap = ITEMS.map((it) => ({
    action_type: it.action_type,
    target_album_title: it.target_album_title,
    target_album_key: it.target_album_key,
    orig_writable: it.orig_writable,
    included: it.included,
    user_modified: Boolean(it.user_modified),
    reason: it.reason
  }));
  undoStack.push(snap);
  if (undoStack.length > 30) undoStack.shift();
  hasUnsavedChanges = true;
  updateUndoButton();
}

function undoLastAction() {
  if (undoStack.length === 0) return;
  const snap = undoStack.pop();
  for (let i = 0; i < ITEMS.length; i++) {
    Object.assign(ITEMS[i], snap[i]);
  }
  updateUndoButton();
  renderGroups();
  if (document.getElementById("lightbox").classList.contains("open") && lbIndex >= 0 && lbGroupItems[lbIndex]) {
    renderLightboxCurrent();
  }
  showToast(T.undo_toast);
}

(function initTheme() {
  try {
    const saved = localStorage.getItem("gphotos_preview_theme");
    if (saved === "light") {
      document.documentElement.setAttribute("data-theme", "light");
    }
  } catch (_e) {}
  const btn = document.getElementById("theme-toggle");
  const syncLabel = () => {
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    btn.textContent = isLight ? T.theme_dark : T.theme_light;
  };
  syncLabel();
  btn.onclick = () => {
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    if (isLight) {
      document.documentElement.removeAttribute("data-theme");
      try { localStorage.setItem("gphotos_preview_theme", "dark"); } catch (_e) {}
    } else {
      document.documentElement.setAttribute("data-theme", "light");
      try { localStorage.setItem("gphotos_preview_theme", "light"); } catch (_e) {}
    }
    syncLabel();
  };
})();

function ensureAlbumEntry(title, albumKey, kind) {
  const clean = (title || "").trim();
  if (!clean) return null;
  let found = AVAILABLE_ALBUMS.find(a => a.title.toLowerCase() === clean.toLowerCase());
  if (!found) {
    found = { title: clean, album_media_key: albumKey || null, kind: kind || "new" };
    AVAILABLE_ALBUMS.push(found);
    AVAILABLE_ALBUMS.sort((a, b) => a.title.localeCompare(b.title, T.locale));
  }
  return found;
}

function assignItemToAlbum(it, targetTitle) {
  const clean = (targetTitle || "").trim();
  if (!clean) return;
  const entry = ensureAlbumEntry(clean, null, "new");
  if (entry && entry.album_media_key) {
    it.action_type = "add_to_existing";
    it.target_album_key = entry.album_media_key;
    it.target_album_title = entry.title;
  } else {
    it.action_type = entry && entry.kind === "noise" ? "noise_album" : "create_and_add";
    it.target_album_key = null;
    it.target_album_title = entry ? entry.title : clean;
  }
  it.orig_writable = true;
  it.included = true;
  it.user_modified = true;
  it.reason = T.manual_assigned_reason;
}

function promptNewAlbumTitle(defaultVal) {
  const raw = window.prompt(T.prompt_new_title, defaultVal || "");
  if (!raw) return null;
  const clean = raw.trim();
  if (!clean) return null;
  if (DATE_WARNING_RE.test(clean)) {
    window.alert(T.date_warning);
  }
  return clean;
}

function buildAlbumSelect(currentTitle, placeholderLabel, onSelected) {
  const sel = document.createElement("select");
  sel.className = "album-select";

  const optCur = document.createElement("option");
  optCur.value = "";
  optCur.textContent = placeholderLabel;
  sel.appendChild(optCur);

  const optNew = document.createElement("option");
  optNew.value = "__NEW__";
  optNew.textContent = T.new_album_opt;
  sel.appendChild(optNew);

  for (const alb of AVAILABLE_ALBUMS) {
    const opt = document.createElement("option");
    opt.value = alb.title;
    const prefix = alb.kind === "existing" ? T.prefix_existing : (alb.kind === "noise" ? T.prefix_noise : T.prefix_new);
    opt.textContent = prefix + alb.title;
    if (currentTitle && alb.title.toLowerCase() === currentTitle.toLowerCase()) {
      opt.selected = true;
    }
    sel.appendChild(opt);
  }

  sel.onchange = () => {
    const val = sel.value;
    if (!val) return;
    if (val === "__NEW__") {
      const newName = promptNewAlbumTitle("");
      if (!newName) {
        sel.value = currentTitle || "";
        return;
      }
      onSelected(newName);
    } else {
      onSelected(val);
    }
  };
  return sel;
}

function refreshMultiSelectBar() {
  const bar = document.getElementById("multi-select-bar");
  const cntEl = document.getElementById("multi-select-count");
  const slot = document.getElementById("multi-select-move-slot");
  if (selectedKeys.size === 0) {
    bar.classList.remove("visible");
    slot.textContent = "";
    return;
  }
  bar.classList.add("visible");
  cntEl.textContent = fmt(T.multi_selected_count, { count: selectedKeys.size });
  slot.textContent = "";
  const moveSel = buildAlbumSelect("", T.multi_move_placeholder, (targetTitle) => {
    const chosen = ITEMS.filter(it => selectedKeys.has(it.media_key));
    if (chosen.length === 0) return;
    pushUndoSnapshot();
    for (const it of chosen) assignItemToAlbum(it, targetTitle);
    selectedKeys.clear();
    lastSelectedIdx = null;
    showToast(fmt(T.multi_moved_toast, { count: chosen.length, title: targetTitle }));
    renderGroups();
  });
  moveSel.className = "bulk-move-select";
  slot.appendChild(moveSel);
}

document.getElementById("multi-include-btn").onclick = () => {
  const chosen = ITEMS.filter(it => selectedKeys.has(it.media_key) && isWritableType(it.action_type));
  if (chosen.length === 0) return;
  pushUndoSnapshot();
  for (const it of chosen) it.included = true;
  selectedKeys.clear();
  lastSelectedIdx = null;
  showToast(fmt(T.multi_included_toast, { count: chosen.length }));
  renderGroups();
};

document.getElementById("multi-exclude-btn").onclick = () => {
  const chosen = ITEMS.filter(it => selectedKeys.has(it.media_key) && isWritableType(it.action_type));
  if (chosen.length === 0) return;
  pushUndoSnapshot();
  for (const it of chosen) it.included = false;
  selectedKeys.clear();
  lastSelectedIdx = null;
  showToast(fmt(T.multi_excluded_toast, { count: chosen.length }));
  renderGroups();
};

document.getElementById("multi-clear-btn").onclick = () => {
  selectedKeys.clear();
  lastSelectedIdx = null;
  renderGroups();
};

function updateStats() {
  const pills = document.getElementById("stats-pills");
  pills.textContent = "";
  let writableIncluded = 0;
  let excludedCount = 0;
  let reviewCount = 0;
  let editedCount = 0;
  const countsByType = {
    all: ITEMS.length,
    add_to_existing: 0,
    create_and_add: 0,
    noise_album: 0,
    unassigned_review: 0,
    skip: 0
  };
  for (const it of ITEMS) {
    if (countsByType[it.action_type] !== undefined) countsByType[it.action_type]++;
    if (it.user_modified) editedCount++;
    if (isWritableType(it.action_type)) {
      if (it.included) writableIncluded++;
      else excludedCount++;
    } else if (it.action_type === "unassigned_review") {
      reviewCount++;
    }
  }
  const defs = [
    [T.stats_writable, writableIncluded],
    [T.stats_review, reviewCount],
    [T.stats_excluded, excludedCount]
  ];
  if (editedCount > 0) defs.push([T.stats_edited, editedCount]);
  for (const [label, val] of defs) {
    const span = document.createElement("span");
    span.className = "pill";
    const b = document.createElement("b");
    b.textContent = String(val);
    span.append(label + ": ", b);
    pills.appendChild(span);
  }
  for (const btn of document.querySelectorAll("#filter-buttons button[data-filter]")) {
    const fk = btn.dataset.filter;
    const base = FILTER_BASE_LABELS[fk] || fk;
    btn.textContent = `${base} (${countsByType[fk] || 0})`;
  }
}

function matchesFilters(it) {
  if (activeFilter !== "all" && it.action_type !== activeFilter) return false;
  if (activeArchetype !== "all" && (it.archetype || "") !== activeArchetype) return false;
  if (onlyModified && !it.user_modified) return false;
  if (onlyExcluded && !(isWritableType(it.action_type) && !it.included)) return false;
  if (onlyLowSim) {
    const isLow = it.action_type === "unassigned_review" || (it.similarity_score !== null && it.similarity_score !== undefined && Number(it.similarity_score) < 0.85);
    if (!isLow) return false;
  }
  if (onlyJudgeApproved) {
    const rsn = String(it.reason || "").toLowerCase();
    if (!rsn.includes("hakem") && !rsn.includes("judge")) return false;
  }
  if (!searchQuery) return true;
  const q = searchQuery.toLowerCase();
  const hay = [
    it.target_album_title || "",
    it.visual_summary || "",
    it.file_name || "",
    it.location_name || "",
    it.reason || "",
    it.media_key || "",
    it.archetype || ""
  ].join(" ").toLowerCase();
  return hay.includes(q);
}

function renderSidebar(groups) {
  const list = document.getElementById("sidebar-list");
  const countEl = document.getElementById("sidebar-group-count");
  list.textContent = "";
  const q = sidebarQuery.toLowerCase();
  const filteredGroups = q
    ? groups.filter(g => g.title.toLowerCase().includes(q))
    : groups;
  countEl.textContent = `${filteredGroups.length} ${T.group_word}`;
  for (const grp of filteredGroups) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sidebar-item" + (activeGroupKey === grp.key ? " active" : "");
    const dot = document.createElement("span");
    dot.className = "dot " + grp.action_type;
    const titleSpan = document.createElement("span");
    titleSpan.className = "sb-title";
    titleSpan.textContent = grp.title;
    titleSpan.title = grp.title;
    const cnt = document.createElement("span");
    cnt.className = "sb-count";
    cnt.textContent = String(grp.items.length);
    btn.append(dot, titleSpan, cnt);
    btn.onclick = () => {
      activeGroupKey = grp.key;
      if (collapsedGroups.has(grp.key)) {
        collapsedGroups.delete(grp.key);
      }
      renderGroups();
      const sec = document.querySelector(`section.album-group[data-group-key="${CSS.escape(grp.key)}"]`);
      if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    list.appendChild(btn);
  }
}

function syncFilterResetButton() {
  const anyActive =
    activeFilter !== "all" ||
    activeArchetype !== "all" ||
    onlyModified ||
    onlyExcluded ||
    onlyLowSim ||
    onlyJudgeApproved ||
    Boolean(searchQuery);
  const resetBtn = document.getElementById("reset-filters-btn");
  if (resetBtn) resetBtn.style.display = anyActive ? "inline-block" : "none";
  const clearSearchBtn = document.getElementById("search-clear-btn");
  if (clearSearchBtn) clearSearchBtn.classList.toggle("visible", Boolean(searchQuery));
}

function formatCardCaption(it) {
  let txt = String(it.visual_summary || it.file_name || it.media_key || "").trim();
  txt = txt.replace(/^Google Fotoğraflar sunucu indeksi\s*\([^)]*\)\s*:\s*/i, "");
  txt = txt.replace(/^Google Photos server index\s*\([^)]*\)\s*:\s*/i, "");
  return txt || it.file_name || it.media_key;
}

function renderGroups() {
  updateStats();
  refreshMultiSelectBar();
  updateUndoButton();
  syncFilterResetButton();
  const container = document.getElementById("main-container");
  container.textContent = "";
  renderedCardOrder = [];

  const visible = ITEMS.filter(matchesFilters);
  if (visible.length === 0) {
    lastRenderedGroups = [];
    renderSidebar([]);
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = T.empty_state;
    container.appendChild(empty);
    return;
  }

  const groupsMap = new Map();
  for (const it of visible) {
    let gTitle = it.target_album_title || "";
    if (it.action_type === "unassigned_review") gTitle = T.unassigned_group_title;
    if (it.action_type === "skip") gTitle = T.skip_group_title;
    const key = it.action_type + "::" + gTitle;
    if (!groupsMap.has(key)) {
      groupsMap.set(key, { key, action_type: it.action_type, title: gTitle, archetype: it.archetype || "", items: [] });
    } else if (!groupsMap.get(key).archetype && it.archetype) {
      groupsMap.get(key).archetype = it.archetype;
    }
    groupsMap.get(key).items.push(it);
  }

  const groups = Array.from(groupsMap.values());
  if (sortMode === "sim_asc") {
    for (const g of groups) {
      g.items.sort((a, b) => (a.similarity_score ?? 2) - (b.similarity_score ?? 2));
    }
  } else if (sortMode === "sim_desc") {
    for (const g of groups) {
      g.items.sort((a, b) => (b.similarity_score ?? -1) - (a.similarity_score ?? -1));
    }
  }

  groups.sort((a, b) => {
    if (sortMode === "title_asc") {
      return a.title.localeCompare(b.title, T.locale);
    }
    if (b.items.length !== a.items.length) return b.items.length - a.items.length;
    return a.title.localeCompare(b.title, T.locale);
  });

  lastRenderedGroups = groups;
  renderSidebar(groups);

  for (const grp of groups) {
    const isCollapsed = collapsedGroups.has(grp.key);
    const sec = document.createElement("section");
    sec.className = `album-group type-${grp.action_type}` + (isCollapsed ? " collapsed" : "");
    sec.dataset.groupKey = grp.key;

    const hdr = document.createElement("div");
    hdr.className = "group-header";

    const titleBox = document.createElement("div");
    titleBox.className = "group-title";
    const collapseBtn = document.createElement("button");
    collapseBtn.type = "button";
    collapseBtn.className = "collapse-btn";
    collapseBtn.textContent = isCollapsed ? "▸" : "▾";
    collapseBtn.title = isCollapsed ? T.expand_group : T.collapse_group;

    const badge = document.createElement("span");
    badge.className = "badge " + grp.action_type;
    badge.textContent = TYPE_LABELS[grp.action_type] || grp.action_type;
    const h2 = document.createElement("strong");
    h2.textContent = grp.title;
    const countSpan = document.createElement("span");
    countSpan.style.color = "var(--muted)";
    countSpan.style.fontSize = "0.84rem";
    const refreshGroupCount = () => {
      if (isWritableType(grp.action_type)) {
        const sel = grp.items.filter(x => x.included).length;
        countSpan.textContent = `${sel} / ${grp.items.length} ${T.selected_ratio}`;
      } else {
        countSpan.textContent = `${grp.items.length} ${T.item_unit}`;
      }
    };
    refreshGroupCount();
    titleBox.append(collapseBtn, badge);
    if (grp.archetype && ARCHETYPE_LABELS[grp.archetype]) {
      const ab = document.createElement("span");
      ab.className = "badge archetype";
      ab.textContent = ARCHETYPE_LABELS[grp.archetype];
      titleBox.append(ab);
    }
    titleBox.append(h2, countSpan);
    const scored = grp.items.filter(x => x.similarity_score !== null && x.similarity_score !== undefined);
    if (scored.length > 0) {
      const avg = scored.reduce((s, x) => s + Number(x.similarity_score), 0) / scored.length;
      const avgBadge = document.createElement("span");
      avgBadge.className = "group-avg-sim";
      avgBadge.textContent = `${T.avg_sim_label} ${avg.toFixed(3)}`;
      titleBox.append(avgBadge);
    }
    titleBox.onclick = (e) => {
      if (e.target.closest("select") || e.target.closest("a")) return;
      if (collapsedGroups.has(grp.key)) collapsedGroups.delete(grp.key);
      else collapsedGroups.add(grp.key);
      renderGroups();
    };
    hdr.appendChild(titleBox);

    const actBox = document.createElement("div");
    actBox.className = "group-actions";

    if (grp.action_type === "create_and_add") {
      const btnRename = document.createElement("button");
      btnRename.className = "btn";
      btnRename.type = "button";
      btnRename.textContent = T.rename_title;
      btnRename.onclick = () => {
        const renamed = promptNewAlbumTitle(grp.title);
        if (!renamed || renamed === grp.title) return;
        pushUndoSnapshot();
        const oldLower = grp.title.toLowerCase();
        const targetItems = ITEMS.filter(
          x => x.action_type === "create_and_add" && (x.target_album_title || "") === grp.title
        );
        const existingIdx = AVAILABLE_ALBUMS.findIndex(a => a.title.toLowerCase() === oldLower && a.kind === "new");
        if (existingIdx !== -1) AVAILABLE_ALBUMS.splice(existingIdx, 1);
        for (const it of targetItems) {
          const wasIncluded = it.included;
          assignItemToAlbum(it, renamed);
          it.included = wasIncluded;
          it.reason = T.rename_reason;
        }
        showToast(fmt(T.rename_toast, { title: renamed }));
        renderGroups();
      };
      actBox.appendChild(btnRename);
    }

    const bulkMove = buildAlbumSelect("", T.move_group_placeholder, (targetTitle) => {
      pushUndoSnapshot();
      for (const it of grp.items) {
        assignItemToAlbum(it, targetTitle);
      }
      showToast(fmt(T.moved_group_toast, { count: grp.items.length, title: targetTitle }));
      renderGroups();
    });
    bulkMove.className = "bulk-move-select";
    actBox.appendChild(bulkMove);

    if (isWritableType(grp.action_type)) {
      const btnAll = document.createElement("button");
      btnAll.className = "btn";
      btnAll.type = "button";
      btnAll.textContent = T.select_all;
      btnAll.onclick = () => {
        pushUndoSnapshot();
        for (const it of grp.items) it.included = true;
        renderGroups();
      };
      const btnNone = document.createElement("button");
      btnNone.className = "btn";
      btnNone.type = "button";
      btnNone.textContent = T.clear_all;
      btnNone.onclick = () => {
        pushUndoSnapshot();
        for (const it of grp.items) it.included = false;
        renderGroups();
      };
      actBox.append(btnAll, btnNone);
    }
    hdr.appendChild(actBox);
    sec.appendChild(hdr);

    if (!isCollapsed) {
      const limit = groupVisibleLimits.get(grp.key) || PAGE_SIZE;
      const shown = grp.items.slice(0, limit);
      const grid = document.createElement("div");
      grid.className = "grid";

      shown.forEach((it, itemPos) => {
        const globalPos = renderedCardOrder.length;
        renderedCardOrder.push(it.media_key);

        const card = document.createElement("article");
        const writable = isWritableType(it.action_type);
        const isMultiSel = selectedKeys.has(it.media_key);
        card.className = "card" + (writable && !it.included ? " excluded" : "") + (isMultiSel ? " multi-selected" : "");

        const thumbWrap = document.createElement("div");
        thumbWrap.className = "thumb-wrap";
        if (it.img_src) {
          const img = document.createElement("img");
          img.loading = "lazy";
          img.src = it.img_src;
          img.alt = it.visual_summary || it.media_key;
          thumbWrap.appendChild(img);
        } else {
          const ph = document.createElement("div");
          ph.className = "thumb-placeholder";
          ph.textContent = it.file_name || T.no_preview;
          thumbWrap.appendChild(ph);
        }

        const selLabel = document.createElement("label");
        selLabel.className = "chip-select";
        selLabel.title = T.card_select_hint;
        const selCb = document.createElement("input");
        selCb.type = "checkbox";
        selCb.checked = isMultiSel;
        selLabel.onclick = (ev) => {
          ev.stopPropagation();
        };
        selCb.onclick = (ev) => {
          ev.stopPropagation();
          const wantChecked = selCb.checked;
          if (ev.shiftKey && lastSelectedIdx !== null) {
            const start = Math.min(lastSelectedIdx, globalPos);
            const end = Math.max(lastSelectedIdx, globalPos);
            for (let k = start; k <= end; k++) {
              if (wantChecked) selectedKeys.add(renderedCardOrder[k]);
              else selectedKeys.delete(renderedCardOrder[k]);
            }
          } else {
            if (wantChecked) selectedKeys.add(it.media_key);
            else selectedKeys.delete(it.media_key);
          }
          lastSelectedIdx = globalPos;
          renderGroups();
        };
        selLabel.append(selCb, T.card_select_label);
        thumbWrap.appendChild(selLabel);

        if (it.is_video) {
          const vc = document.createElement("span");
          vc.className = "chip-video";
          vc.textContent = "VIDEO";
          thumbWrap.appendChild(vc);
        }
        if (it.similarity_score !== null && it.similarity_score !== undefined) {
          const scoreVal = Number(it.similarity_score);
          const sc = document.createElement("span");
          const scoreTier = scoreVal >= 0.88 ? "score-high" : (scoreVal >= 0.78 ? "score-mid" : "score-low");
          sc.className = "chip-score " + scoreTier;
          sc.textContent = scoreVal.toFixed(3);
          thumbWrap.appendChild(sc);
        }
        if (it.location_name) {
          const lc = document.createElement("span");
          lc.className = "chip-loc";
          lc.textContent = it.location_name;
          thumbWrap.appendChild(lc);
        }
        if (it.user_modified) {
          const ec = document.createElement("span");
          ec.className = "chip-edited";
          ec.textContent = T.edited_badge;
          thumbWrap.appendChild(ec);
        }
        thumbWrap.onclick = () => openLightbox(it, grp.items, itemPos);

        const body = document.createElement("div");
        body.className = "card-body";
        const sum = document.createElement("div");
        sum.className = "card-summary";
        sum.textContent = formatCardCaption(it);

        const selAlbum = buildAlbumSelect(
          it.target_album_title || "",
          writable ? T.change_album_placeholder : T.assign_album_placeholder,
          (targetTitle) => {
            pushUndoSnapshot();
            assignItemToAlbum(it, targetTitle);
            showToast(fmt(T.moved_card_toast, { title: targetTitle }));
            renderGroups();
          }
        );

        const ftr = document.createElement("div");
        ftr.className = "card-footer";
        if (writable) {
          const lbl = document.createElement("label");
          const cb = document.createElement("input");
          cb.type = "checkbox";
          cb.checked = it.included;
          cb.onchange = () => {
            pushUndoSnapshot();
            it.included = cb.checked;
            card.classList.toggle("excluded", !it.included);
            refreshGroupCount();
            updateStats();
          };
          lbl.append(cb, T.include_label);
          ftr.appendChild(lbl);
        } else {
          const st = document.createElement("span");
          st.style.color = "var(--muted)";
          st.textContent = TYPE_LABELS[it.action_type] || it.action_type;
          ftr.appendChild(st);
        }

        const a = document.createElement("a");
        a.href = it.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = T.open_external;
        ftr.appendChild(a);

        body.append(sum, selAlbum, ftr);
        card.append(thumbWrap, body);
        grid.appendChild(card);
      });

      sec.appendChild(grid);

      if (grp.items.length > shown.length) {
        const remaining = grp.items.length - shown.length;
        const bar = document.createElement("div");
        bar.className = "group-more-bar";
        const btnMore = document.createElement("button");
        btnMore.type = "button";
        btnMore.className = "btn";
        btnMore.textContent = fmt(T.show_more, { step: Math.min(PAGE_SIZE, remaining), rem: remaining });
        btnMore.onclick = () => {
          groupVisibleLimits.set(grp.key, shown.length + PAGE_SIZE);
          renderGroups();
        };
        const btnAllItems = document.createElement("button");
        btnAllItems.type = "button";
        btnAllItems.className = "btn";
        btnAllItems.textContent = fmt(T.show_all, { total: grp.items.length });
        btnAllItems.onclick = () => {
          groupVisibleLimits.set(grp.key, grp.items.length);
          renderGroups();
        };
        bar.append(btnMore, btnAllItems);
        sec.appendChild(bar);
      }
    }

    container.appendChild(sec);
  }
}

function renderLightboxCurrent() {
  if (lbIndex < 0 || lbIndex >= lbGroupItems.length) return;
  const it = lbGroupItems[lbIndex];
  const img = document.getElementById("lb-img");
  img.src = it.img_src || "";
  img.style.display = it.img_src ? "block" : "none";
  document.getElementById("lb-link").href = it.url;
  document.getElementById("lb-counter").textContent = `${lbIndex + 1} / ${lbGroupItems.length}`;
  document.getElementById("lb-prev").disabled = lbIndex <= 0;
  document.getElementById("lb-next").disabled = lbIndex >= lbGroupItems.length - 1;

  const meta = document.getElementById("lb-meta");
  meta.textContent = "";
  const lines = [
    [T.lb_target_album, it.target_album_title || "-"],
    [T.lb_status_archetype, [TYPE_LABELS[it.action_type] || it.action_type, ARCHETYPE_LABELS[it.archetype] || ""].filter(Boolean).join(" · ")],
    [T.lb_visual_summary, it.visual_summary || "-"],
    [T.lb_file_location, [it.file_name, it.location_name].filter(Boolean).join(" · ") || "-"],
    [T.lb_reason, it.reason || "-"],
    [T.lb_media_key, it.media_key]
  ];
  for (const [k, v] of lines) {
    const rowEl = document.createElement("div");
    rowEl.className = "lb-meta-row";
    const strong = document.createElement("strong");
    strong.textContent = k;
    const valSpan = document.createElement("span");
    valSpan.textContent = v;
    if (k === T.lb_media_key && navigator.clipboard) {
      const wrap = document.createElement("div");
      wrap.style.display = "flex";
      wrap.style.alignItems = "center";
      wrap.style.justifyContent = "space-between";
      wrap.style.gap = "6px";
      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "btn";
      copyBtn.textContent = T.copy_key;
      copyBtn.onclick = () => {
        navigator.clipboard.writeText(it.media_key).then(() => showToast(T.copied_toast));
      };
      wrap.append(valSpan, copyBtn);
      rowEl.append(strong, wrap);
    } else {
      rowEl.append(strong, valSpan);
    }
    meta.appendChild(rowEl);
  }

  const qa = document.getElementById("lb-quick-actions");
  qa.textContent = "";
  const writable = isWritableType(it.action_type);
  if (writable) {
    const lbl = document.createElement("label");
    lbl.style.display = "inline-flex";
    lbl.style.alignItems = "center";
    lbl.style.gap = "6px";
    lbl.style.cursor = "pointer";
    lbl.style.fontSize = "0.84rem";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = it.included;
    cb.onchange = () => {
      pushUndoSnapshot();
      it.included = cb.checked;
      renderGroups();
      showToast(it.included ? T.included_toast : T.excluded_toast);
    };
    lbl.append(cb, T.lb_include_space);
    qa.appendChild(lbl);
  }
  const sel = buildAlbumSelect(
    it.target_album_title || "",
    writable ? T.change_album_placeholder : T.assign_album_placeholder,
    (targetTitle) => {
      pushUndoSnapshot();
      assignItemToAlbum(it, targetTitle);
      renderGroups();
      renderLightboxCurrent();
      showToast(fmt(T.lb_assigned_toast, { title: targetTitle }));
    }
  );
  qa.appendChild(sel);
}

function openLightbox(it, groupItems, indexInGroup) {
  lbGroupItems = groupItems || [it];
  lbIndex = typeof indexInGroup === "number" ? indexInGroup : 0;
  renderLightboxCurrent();
  document.getElementById("lightbox").classList.add("open");
}

document.getElementById("lb-prev").onclick = () => {
  if (lbIndex > 0) {
    lbIndex--;
    renderLightboxCurrent();
  }
};
document.getElementById("lb-next").onclick = () => {
  if (lbIndex < lbGroupItems.length - 1) {
    lbIndex++;
    renderLightboxCurrent();
  }
};
document.getElementById("lb-close").onclick = () => {
  document.getElementById("lightbox").classList.remove("open");
};
document.getElementById("lightbox").onclick = (e) => {
  if (e.target.id === "lightbox") e.target.classList.remove("open");
};

document.addEventListener("keydown", (e) => {
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  const inInput = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  const lbOpen = document.getElementById("lightbox").classList.contains("open");
  const scModal = document.getElementById("shortcuts-modal");
  const jobsModalEl = document.getElementById("jobs-modal");
  if (e.key === "Escape") {
    if (jobsModalEl && jobsModalEl.classList.contains("open")) {
      jobsModalEl.classList.remove("open");
      return;
    }
    if (scModal && scModal.classList.contains("open")) {
      scModal.classList.remove("open");
      return;
    }
    if (lbOpen) {
      document.getElementById("lightbox").classList.remove("open");
      return;
    }
    if (!inInput && selectedKeys.size > 0) {
      selectedKeys.clear();
      lastSelectedIdx = null;
      renderGroups();
      return;
    }
  }
  if (inInput) return;
  if (e.key === "/") {
    e.preventDefault();
    const sEl = document.getElementById("search-input");
    if (sEl) {
      sEl.focus();
      sEl.select();
    }
    return;
  }
  if (e.key === "?" && scModal) {
    e.preventDefault();
    scModal.classList.toggle("open");
    return;
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
    e.preventDefault();
    undoLastAction();
    return;
  }
  if (!lbOpen) return;
  if (e.key === "ArrowLeft" && lbIndex > 0) {
    e.preventDefault();
    lbIndex--;
    renderLightboxCurrent();
  } else if (e.key === "ArrowRight" && lbIndex < lbGroupItems.length - 1) {
    e.preventDefault();
    lbIndex++;
    renderLightboxCurrent();
  } else if (e.key === " ") {
    const it = lbGroupItems[lbIndex];
    if (it && isWritableType(it.action_type)) {
      e.preventDefault();
      pushUndoSnapshot();
      it.included = !it.included;
      renderGroups();
      renderLightboxCurrent();
      showToast(it.included ? T.included_toast : T.excluded_toast);
    }
  }
});

document.getElementById("undo-btn").onclick = undoLastAction;

document.getElementById("sidebar-toggle").onclick = () => {
  document.getElementById("album-sidebar").classList.toggle("hidden");
};

document.getElementById("collapse-all-btn").onclick = () => {
  for (const grp of lastRenderedGroups) collapsedGroups.add(grp.key);
  renderGroups();
};
document.getElementById("expand-all-btn").onclick = () => {
  collapsedGroups.clear();
  renderGroups();
};

document.getElementById("search-input").addEventListener("input", (e) => {
  searchQuery = e.target.value.trim();
  renderGroups();
});

const searchClearBtn = document.getElementById("search-clear-btn");
if (searchClearBtn) {
  searchClearBtn.onclick = () => {
    const sEl = document.getElementById("search-input");
    if (sEl) sEl.value = "";
    searchQuery = "";
    renderGroups();
  };
}

const sidebarSearchEl = document.getElementById("sidebar-search");
if (sidebarSearchEl) {
  sidebarSearchEl.addEventListener("input", (e) => {
    sidebarQuery = e.target.value.trim();
    renderSidebar(lastRenderedGroups);
  });
}

const resetFiltersBtn = document.getElementById("reset-filters-btn");
if (resetFiltersBtn) {
  resetFiltersBtn.onclick = () => {
    activeFilter = "all";
    activeArchetype = "all";
    onlyModified = false;
    onlyExcluded = false;
    onlyLowSim = false;
    onlyJudgeApproved = false;
    searchQuery = "";
    const sEl = document.getElementById("search-input");
    if (sEl) sEl.value = "";
    document.querySelectorAll("#filter-buttons button").forEach(b => b.classList.toggle("active", b.dataset.filter === "all"));
    document.querySelectorAll("#archetype-buttons button").forEach(b => b.classList.toggle("active", b.dataset.archetype === "all"));
    ["toggle-modified", "toggle-excluded", "toggle-low-sim", "toggle-judge"].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.classList.remove("active");
    });
    renderGroups();
  };
}

document.getElementById("sort-select").addEventListener("change", (e) => {
  sortMode = e.target.value;
  renderGroups();
});

document.getElementById("density-select").addEventListener("change", (e) => {
  document.documentElement.style.setProperty("--card-min", e.target.value + "px");
});

document.getElementById("filter-buttons").addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-filter]");
  if (!btn) return;
  activeFilter = btn.dataset.filter;
  for (const b of document.querySelectorAll("#filter-buttons button")) {
    b.classList.toggle("active", b === btn);
  }
  renderGroups();
});

document.getElementById("archetype-buttons").addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-archetype]");
  if (!btn) return;
  activeArchetype = btn.dataset.archetype;
  for (const b of document.querySelectorAll("#archetype-buttons button")) {
    b.classList.toggle("active", b === btn);
  }
  renderGroups();
});

document.getElementById("toggle-modified").onclick = (e) => {
  onlyModified = !onlyModified;
  e.currentTarget.classList.toggle("active", onlyModified);
  renderGroups();
};

document.getElementById("toggle-excluded").onclick = (e) => {
  onlyExcluded = !onlyExcluded;
  e.currentTarget.classList.toggle("active", onlyExcluded);
  renderGroups();
};

document.getElementById("toggle-low-sim").onclick = (e) => {
  onlyLowSim = !onlyLowSim;
  e.currentTarget.classList.toggle("active", onlyLowSim);
  renderGroups();
};

document.getElementById("toggle-judge").onclick = (e) => {
  onlyJudgeApproved = !onlyJudgeApproved;
  e.currentTarget.classList.toggle("active", onlyJudgeApproved);
  renderGroups();
};

const shortcutsBtn = document.getElementById("shortcuts-btn");
const shortcutsModal = document.getElementById("shortcuts-modal");
if (shortcutsBtn && shortcutsModal) {
  shortcutsBtn.onclick = () => shortcutsModal.classList.toggle("open");
  document.getElementById("shortcuts-close").onclick = () => shortcutsModal.classList.remove("open");
  shortcutsModal.onclick = (e) => {
    if (e.target === shortcutsModal) shortcutsModal.classList.remove("open");
  };
}

const statusBtn = document.getElementById("status-btn");
const statusDrawer = document.getElementById("status-drawer");
if (statusBtn && statusDrawer) {
  statusBtn.onclick = async () => {
    if (statusDrawer.style.display !== "none") {
      statusDrawer.style.display = "none";
      return;
    }
    try {
      const resp = await fetch("/api/status");
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || "HTTP error");
      const st = data.stats || {};
      const bySt = st.photos_by_status || {};
      statusDrawer.textContent = "";
      const parts = [
        `${T.stats_total}: ${st.total_photos ?? 0}`,
        `analyzed: ${bySt.analyzed ?? 0}`,
        `organized: ${bySt.organized ?? 0}`,
        `pending: ${bySt.pending ?? 0}`,
        `skipped_video: ${bySt.skipped_video ?? 0}`,
        `noise: ${st.noise_count ?? 0}`,
        `albums: ${st.eligible_owned_albums ?? 0}/${st.owned_albums ?? 0}`
      ];
      for (const p of parts) {
        const span = document.createElement("span");
        span.textContent = p;
        statusDrawer.appendChild(span);
      }
      statusDrawer.style.display = "flex";
    } catch (err) {
      showToast(String(err));
    }
  };
}

const moreFiltersBtn = document.getElementById("more-filters-btn");
const moreFiltersPop = document.getElementById("more-filters-popover");
if (moreFiltersBtn && moreFiltersPop) {
  moreFiltersBtn.onclick = (e) => {
    e.stopPropagation();
    moreFiltersPop.classList.toggle("open");
  };
  document.addEventListener("click", (e) => {
    if (moreFiltersPop.classList.contains("open") && !e.target.closest(".more-filters-wrap")) {
      moreFiltersPop.classList.remove("open");
    }
  });
}

window.addEventListener("scroll", () => {
  document.getElementById("scroll-top-btn").classList.toggle("visible", window.scrollY > 400);
});
document.getElementById("scroll-top-btn").onclick = () => {
  window.scrollTo({ top: 0, behavior: "smooth" });
};

window.addEventListener("beforeunload", (e) => {
  if (hasUnsavedChanges) {
    e.preventDefault();
    e.returnValue = "";
  }
});

function buildExportDoc() {
  const assignedKeys = new Set();
  const exportedActions = ITEMS.map((it) => {
    if (isWritableType(it.action_type) && !it.included) {
      return {
        media_key: it.media_key,
        dedup_key: it.dedup_key,
        action_type: "skip",
        target_album_title: null,
        target_album_key: null,
        similarity_score: it.similarity_score,
        reason: T.excluded_reason,
        archetype: it.archetype || null
      };
    }
    if (isWritableType(it.action_type)) {
      assignedKeys.add(it.media_key);
    }
    return {
      media_key: it.media_key,
      dedup_key: it.dedup_key,
      action_type: it.action_type,
      target_album_title: it.target_album_title,
      target_album_key: it.target_album_key,
      similarity_score: it.similarity_score,
      reason: it.reason,
      archetype: it.archetype || null
    };
  });
  const remainingUnassigned = UNASSIGNED_REVIEW.map((u) => {
    const remKeys = (u.media_keys || []).filter(k => !assignedKeys.has(k));
    return {
      cluster_id: u.cluster_id,
      suggested_title: u.suggested_title,
      photo_count: remKeys.length,
      best_candidate_album: u.best_candidate_album,
      best_similarity: u.best_similarity,
      archetype: u.archetype || null,
      media_keys: remKeys
    };
  }).filter(u => u.photo_count > 0);
  return {
    plan_run_id: PLAN_META.plan_run_id,
    generated_at: PLAN_META.generated_at,
    total_photos: exportedActions.length,
    actions: exportedActions,
    unassigned_review: remainingUnassigned
  };
}

document.getElementById("export-btn").onclick = () => {
  const outDoc = buildExportDoc();
  const blob = new Blob([JSON.stringify(outDoc, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "plan.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  hasUnsavedChanges = false;
  showToast(T.exported_toast);
};

const saveServerBtn = document.getElementById("save-server-btn");
if (saveServerBtn) {
  saveServerBtn.onclick = async () => {
    saveServerBtn.disabled = true;
    saveServerBtn.textContent = T.saving_server;
    try {
      const resp = await fetch("/api/save-plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildExportDoc())
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        throw new Error(data.error || ("HTTP " + resp.status));
      }
      hasUnsavedChanges = false;
      showToast(T.saved_server_toast);
    } catch (err) {
      window.alert(T.save_server_err + (err && err.message ? err.message : String(err)));
    } finally {
      saveServerBtn.disabled = false;
      saveServerBtn.textContent = T.save_server;
    }
  };
}

const jobsBtn = document.getElementById("jobs-btn");
const jobsModal = document.getElementById("jobs-modal");
if (SERVE_MODE && jobsBtn && jobsModal) {
  let jobsPollTimer = null;
  let lastSeenCompletedId = null;

  const jobsActionButtons = [
    "job-run-scan",
    "job-run-analyze",
    "job-run-plan",
    "job-run-execute",
    "job-run-sync",
    "job-run-doctor",
    "job-run-estimate",
    "job-run-backfill",
    "job-run-geo",
    "job-run-cleanup"
  ].map(id => document.getElementById(id)).filter(Boolean);

  const confirmExecuteCb = document.getElementById("job-execute-confirm");
  const executeRunBtn = document.getElementById("job-run-execute");
  const cancelJobBtn = document.getElementById("jobs-cancel-btn");
  const statusPill = document.getElementById("jobs-status-pill");
  const logBox = document.getElementById("jobs-log-box");
  const logMeta = document.getElementById("jobs-log-meta");

  const syncExecuteDisabled = (isRunning) => {
    if (executeRunBtn) {
      executeRunBtn.disabled = isRunning || !(confirmExecuteCb && confirmExecuteCb.checked);
    }
  };
  if (confirmExecuteCb) {
    confirmExecuteCb.onchange = () => {
      const running = statusPill && statusPill.classList.contains("running");
      syncExecuteDisabled(Boolean(running));
    };
  }

  const renderJobSnapshot = (snap) => {
    const active = snap.active_job || null;
    const job = active || snap.last_job || null;
    const isRunning = Boolean(active);

    for (const b of jobsActionButtons) {
      if (b !== executeRunBtn) b.disabled = isRunning;
    }
    syncExecuteDisabled(isRunning);
    if (cancelJobBtn) cancelJobBtn.style.display = isRunning ? "inline-block" : "none";

    if (statusPill) {
      const st = job ? job.status : "ready";
      const labelMap = {
        ready: T.jobs_ready,
        running: T.jobs_running,
        completed: T.jobs_succeeded,
        failed: T.jobs_failed,
        cancelled: T.jobs_cancelled
      };
      statusPill.className = "jobs-status-pill" + (job ? " " + st : "");
      statusPill.textContent = job ? `${job.action}: ${labelMap[st] || st}` : T.jobs_ready;
    }

    if (logMeta) {
      logMeta.textContent = job ? `${job.job_id} · exit=${job.exit_code ?? "-"}` : "";
    }
    if (logBox) {
      const lines = job && Array.isArray(job.logs) ? job.logs : [];
      logBox.textContent = lines.length > 0 ? lines.join("\n") : T.jobs_log_empty;
      logBox.scrollTop = logBox.scrollHeight;
    }

    if (isRunning) {
      if (!jobsPollTimer) {
        jobsPollTimer = window.setInterval(() => { refreshJobs(); }, 1500);
      }
    } else if (jobsPollTimer) {
      window.clearInterval(jobsPollTimer);
      jobsPollTimer = null;
    }

    if (!isRunning && job && job.action === "plan" && job.status === "completed" && job.job_id !== lastSeenCompletedId) {
      lastSeenCompletedId = job.job_id;
      showToast(T.jobs_plan_reloading);
      window.setTimeout(() => { window.location.reload(); }, 900);
    } else if (!isRunning && job && job.job_id) {
      lastSeenCompletedId = job.job_id;
    }
  };

  async function refreshJobs() {
    try {
      const resp = await fetch("/api/jobs");
      const data = await resp.json();
      if (resp.ok && data.ok) {
        renderJobSnapshot(data);
      }
    } catch (_) {
      // ignore transient poll errors
    }
  }

  async function startJob(action, options) {
    try {
      const resp = await fetch("/api/jobs/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, options: options || {} })
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        throw new Error(data.error || ("HTTP " + resp.status));
      }
      showToast(T.jobs_started_toast + action);
      renderJobSnapshot({ active_job: data.job, last_job: data.job });
    } catch (err) {
      showToast(err && err.message ? err.message : String(err));
      refreshJobs();
    }
  }

  jobsBtn.onclick = () => {
    jobsModal.classList.add("open");
    refreshJobs();
  };
  document.getElementById("jobs-close").onclick = () => {
    jobsModal.classList.remove("open");
  };
  jobsModal.onclick = (e) => {
    if (e.target === jobsModal) jobsModal.classList.remove("open");
  };

  if (cancelJobBtn) {
    cancelJobBtn.onclick = async () => {
      try {
        await fetch("/api/jobs/cancel", { method: "POST" });
        refreshJobs();
      } catch (err) {
        showToast(String(err));
      }
    };
  }

  document.getElementById("job-run-scan").onclick = () => {
    const limitVal = Number(document.getElementById("job-scan-limit").value);
    const resumeVal = Boolean(document.getElementById("job-scan-resume").checked);
    startJob("scan", { limit: limitVal, resume: resumeVal });
  };
  document.getElementById("job-run-analyze").onclick = () => startJob("analyze", {});
  document.getElementById("job-run-plan").onclick = () => {
    const onlyCached = Boolean(document.getElementById("job-plan-cached").checked);
    startJob("plan", { only_cached_embeddings: onlyCached });
  };
  document.getElementById("job-run-execute").onclick = () => {
    const confirmed = Boolean(confirmExecuteCb && confirmExecuteCb.checked);
    startJob("execute", { confirmed });
  };
  document.getElementById("job-run-sync").onclick = () => startJob("sync-albums", {});
  document.getElementById("job-run-doctor").onclick = () => startJob("doctor", {});
  document.getElementById("job-run-estimate").onclick = () => startJob("estimate", {});
  document.getElementById("job-run-backfill").onclick = () => startJob("backfill-metadata", {});
  document.getElementById("job-run-geo").onclick = () => startJob("geo-enrich", {});
  document.getElementById("job-run-cleanup").onclick = () => startJob("cleanup", {});
}

renderGroups();
