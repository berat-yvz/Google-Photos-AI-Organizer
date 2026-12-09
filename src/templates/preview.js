const I18N = {
  tr: {
    app_title: "Fotoğraf Düzenleyici",
    summary_inline: "{writable} eklenecek · {total} fotoğraf",
    summary_empty: "Henüz plan oluşturulmadı",
    mode_serve: "Canlı Panel",
    mode_dry: "Önizleme Modu",
    sidebar_title: "Albümler",
    sidebar_all_albums: "Tüm Albümler",
    sidebar_search: "Albüm ara...",
    search_placeholder: "Fotoğraf, konum veya albüm ara...",
    view_btn: "Görünüm",
    label_sort: "Sıralama",
    label_density: "Kart Boyutu",
    label_category: "Kategori",
    label_quick: "Hızlı Filtre",
    sort_count_desc: "En Çok Fotoğraf",
    sort_title_asc: "Albüm Adı (A–Z)",
    sort_sim_asc: "Düşük Eşleşme Önce",
    sort_sim_desc: "Yüksek Eşleşme Önce",
    density_compact: "Küçük",
    density_standard: "Orta",
    density_large: "Büyük",
    collapse_all: "Daralt",
    expand_all: "Genişlet",
    reset_filters: "Sıfırla",
    toggle_modified: "Düzenlenenler",
    toggle_excluded: "Çıkarılanlar",
    toggle_low_sim: "Düşük Güven",
    toggle_judge: "AI Onaylı",
    undo: "Geri Al",
    undo_toast: "Son işlem geri alındı",
    save_server: "Kaydet",
    saving_server: "Kaydediliyor...",
    saved_server_toast: "Kaydedildi · İşlemler sekmesinden uygulayabilirsiniz",
    save_server_err: "Kaydetme hatası: ",
    export_btn: "Planı İndir",
    exported_toast: "plan.json indirildi",
    status_btn: "Durum",
    jobs_btn: "İşlemler",
    jobs_modal_title: "İşlemler",
    jobs_modal_sub: "Tarama, analiz, planlama ve uygulama adımlarını buradan çalıştırın.",
    jobs_ready: "Hazır",
    jobs_running: "Çalışıyor",
    jobs_completed: "Tamamlandı",
    jobs_failed: "Hata",
    jobs_cancelled: "Durduruldu",
    jobs_cancel: "Durdur",
    jobs_scan_title: "Kütüphaneyi Tara",
    jobs_scan_desc: "Yeni fotoğrafları bulur ve önbelleğe alır.",
    jobs_scan_limit: "Adet",
    jobs_scan_resume: "Kaldığı yerden",
    jobs_scan_run: "Tara",
    jobs_analyze_title: "Görselleri Analiz Et",
    jobs_analyze_desc: "Ön filtreler ve yapay zeka ile fotoğrafları sınıflandırır.",
    jobs_analyze_run: "Analiz Et",
    jobs_plan_title: "Albüm Planı Oluştur",
    jobs_plan_desc: "Fotoğrafları tematik albümlere gruplar (hesaba yazmaz).",
    jobs_plan_cached: "Yalnızca önbellek",
    jobs_plan_run: "Planla",
    jobs_execute_title: "Google Fotoğraflar'a Uygula",
    jobs_execute_desc: "Onaylanan planı gerçek hesabınızdaki albümlere yazar.",
    jobs_execute_confirm: "Hesabıma uygula",
    jobs_execute_run: "Uygula",
    jobs_maint_label: "Yardımcı Komutlar",
    jobs_login_btn: "Google Oturumu Aç",
    jobs_sync_btn: "Albümleri Senkronize Et",
    jobs_audit_btn: "Albüm Denetimi",
    jobs_doctor_btn: "Sistem Kontrolü",
    jobs_estimate_btn: "Maliyet Tahmini",
    jobs_backfill_btn: "Metaveri Tamamla",
    jobs_geo_btn: "Konum Zenginleştir",
    jobs_cleanup_btn: "Önbellek Temizle",
    jobs_log_title: "İşlem Günlüğü",
    jobs_copy_btn: "Kopyala",
    jobs_copied_toast: "Günlük panoya kopyalandı",
    jobs_log_empty: "Henüz bir işlem çalıştırılmadı. Yukarıdan bir adım seçerek başlayın.",
    jobs_started_toast: "Başlatıldı: ",
    jobs_plan_reloading: "Plan hazır, ekran yenileniyor...",
    recommended_badge: "Önerilen",
    unsaved_switch_hint: "Kaydedilmemiş albüm değişiklikleriniz var — uygulamadan önce Kaydet'e basın.",
    stat_total: "Toplam Fotoğraf",
    stat_pending: "Analiz Bekleyen",
    stat_pending_sub: "Adım 2 için hazır",
    stat_analyzed: "Planlanabilir",
    stat_analyzed_sub: "Adım 3 için hazır",
    stat_organized: "Düzenlenen",
    stat_organized_sub: "Albümlere yerleştirildi",
    stat_albums_fmt: "{active} / {owned} aktif albüm",
    action_labels: {
      "init-login": "Google Oturumu",
      scan: "Kütüphaneyi Tara",
      analyze: "Görsel Analiz",
      plan: "Albüm Planlama",
      execute: "Google Fotoğraflar'a Uygula",
      "sync-albums": "Albümleri Senkronize Et",
      "audit-albums": "Albüm Denetimi",
      doctor: "Sistem Kontrolü",
      estimate: "Maliyet Tahmini",
      "backfill-metadata": "Metaveri Tamamla",
      "geo-enrich": "Konum Zenginleştir",
      cleanup: "Önbellek Temizle"
    },
    shortcuts_title: "Klavye Kısayolları",
    shortcuts_items: [
      "/ : Arama kutusuna odaklan",
      "← / → : Fotoğraflar arasında gezin",
      "Boşluk : Plana ekle veya çıkar",
      "Ctrl + Z : Son işlemi geri al",
      "Shift + Tık : Toplu seçim",
      "ESC : Pencereyi kapat veya seçimi temizle"
    ],
    empty_plan_title: "Henüz albüm planı yok",
    empty_plan_desc: "Başlamak için İşlemler panelinden fotoğraflarınızı tarayıp plan oluşturabilirsiniz.",
    empty_plan_cta: "İşlemler Panelini Aç",
    empty_filter_title: "Sonuç bulunamadı",
    empty_filter_desc: "Mevcut arama veya filtre ölçütlerine uyan fotoğraf yok.",
    unassigned_group_title: "İnceleme Bekleyenler",
    skip_group_title: "Atlananlar",
    selected_ratio: "seçili",
    item_unit: "fotoğraf",
    rename_title: "Başlığı Düzenle",
    rename_toast: "Albüm adı \"{title}\" olarak güncellendi",
    rename_reason: "Önizlemede albüm başlığı düzenlendi",
    move_group_placeholder: "Grubu taşı...",
    moved_group_toast: "{count} fotoğraf \"{title}\" albümüne taşındı",
    select_all: "Tümünü Ekle",
    clear_all: "Tümünü Çıkar",
    no_preview: "Önizleme yok",
    edited_badge: "Düzenlendi",
    move_card_placeholder: "Taşı...",
    moved_card_toast: "\"{title}\" albümüne taşındı",
    show_more: "Daha fazla göster (+{step})",
    show_all: "Tümünü göster ({total})",
    new_album_opt: "+ Yeni albüm...",
    prompt_new_title: "Yeni albüm adını girin (tarih, ay veya yıl içermemeli):",
    date_warning: "Uyarı: Başlık tarih veya yıl içeriyor olabilir.",
    manual_assigned_reason: "Önizlemede manuel atandı",
    excluded_reason: "Önizlemede çıkarıldı",
    lb_prev: "← Önceki",
    lb_next: "Sonraki →",
    lb_close: "Kapat",
    lb_open_gphotos: "Google Fotoğraflar ↗",
    lb_shortcuts: "← / → Gezinme · Boşluk Dahil Et/Çıkar · ESC Kapat",
    lb_album: "Hedef Albüm",
    lb_summary: "Açıklama",
    lb_location: "Konum",
    lb_file: "Dosya",
    lb_include_btn: "Plana Dahil",
    lb_excluded_btn: "Plandan Çıkarıldı",
    included_toast: "Plana eklendi",
    excluded_toast: "Plandan çıkarıldı",
    card_select_label: "Seç",
    multi_selected_count: "{count} seçili",
    multi_move_placeholder: "Albüme taşı...",
    multi_include: "Dahil Et",
    multi_exclude: "Çıkar",
    multi_clear: "Temizle",
    multi_moved_toast: "{count} fotoğraf \"{title}\" albümüne taşındı",
    scroll_top: "↑ Yukarı",
    filter_labels: {
      all: "Tümü",
      add_to_existing: "Mevcut",
      create_and_add: "Yeni",
      noise_album: "Gürültü",
      unassigned_review: "İnceleme",
      skip: "Atlanan"
    },
    type_labels: {
      add_to_existing: "Mevcut Albüm",
      create_and_add: "Yeni Albüm",
      noise_album: "Gürültü",
      unassigned_review: "İnceleme",
      skip: "Atlanan"
    },
    archetype_labels: {
      all: "Tümü",
      travel_destination: "Gezi",
      event_celebration: "Etkinlik",
      people_pets: "Kişiler",
      ongoing_theme: "Tema"
    }
  },
  en: {
    app_title: "Photo Organizer",
    summary_inline: "{writable} to add · {total} photos",
    summary_empty: "No plan generated yet",
    mode_serve: "Live Panel",
    mode_dry: "Preview Mode",
    sidebar_title: "Albums",
    sidebar_all_albums: "All Albums",
    sidebar_search: "Filter albums...",
    search_placeholder: "Search photos, places, or albums...",
    view_btn: "View",
    label_sort: "Sort",
    label_density: "Grid Size",
    label_category: "Category",
    label_quick: "Quick Filter",
    sort_count_desc: "Most Photos",
    sort_title_asc: "Album Title (A–Z)",
    sort_sim_asc: "Lowest Match First",
    sort_sim_desc: "Highest Match First",
    density_compact: "Small",
    density_standard: "Medium",
    density_large: "Large",
    collapse_all: "Collapse",
    expand_all: "Expand",
    reset_filters: "Reset",
    toggle_modified: "Edited",
    toggle_excluded: "Excluded",
    toggle_low_sim: "Low Confidence",
    toggle_judge: "AI Verified",
    undo: "Undo",
    undo_toast: "Last change undone",
    save_server: "Save",
    saving_server: "Saving...",
    saved_server_toast: "Saved · Ready to apply from Actions tab",
    save_server_err: "Save failed: ",
    export_btn: "Download Plan",
    exported_toast: "Downloaded plan.json",
    status_btn: "Status",
    jobs_btn: "Actions",
    jobs_modal_title: "Actions",
    jobs_modal_sub: "Run scan, analyze, plan, and apply steps right from here.",
    jobs_ready: "Ready",
    jobs_running: "Running",
    jobs_completed: "Completed",
    jobs_failed: "Failed",
    jobs_cancelled: "Stopped",
    jobs_cancel: "Stop",
    jobs_scan_title: "Scan Library",
    jobs_scan_desc: "Finds new photos and caches thumbnails.",
    jobs_scan_limit: "Limit",
    jobs_scan_resume: "Resume",
    jobs_scan_run: "Scan",
    jobs_analyze_title: "Analyze Photos",
    jobs_analyze_desc: "Runs local prefilters and AI classification.",
    jobs_analyze_run: "Analyze",
    jobs_plan_title: "Build Album Plan",
    jobs_plan_desc: "Groups photos into thematic albums (dry-run).",
    jobs_plan_cached: "Cached only",
    jobs_plan_run: "Plan",
    jobs_execute_title: "Apply to Google Photos",
    jobs_execute_desc: "Writes the approved plan into your live account.",
    jobs_execute_confirm: "Apply to my account",
    jobs_execute_run: "Apply",
    jobs_maint_label: "Utility Commands",
    jobs_login_btn: "Sign in to Google",
    jobs_sync_btn: "Sync Albums",
    jobs_audit_btn: "Audit Albums",
    jobs_doctor_btn: "System Check",
    jobs_estimate_btn: "Cost Estimate",
    jobs_backfill_btn: "Backfill Metadata",
    jobs_geo_btn: "Geo-Enrich",
    jobs_cleanup_btn: "Clean Cache",
    jobs_log_title: "Activity Log",
    jobs_copy_btn: "Copy",
    jobs_copied_toast: "Log copied to clipboard",
    jobs_log_empty: "No activity yet. Pick a step above to get started.",
    jobs_started_toast: "Started: ",
    jobs_plan_reloading: "Plan ready, refreshing...",
    recommended_badge: "Next Step",
    unsaved_switch_hint: "You have unsaved album edits — click Save before applying.",
    stat_total: "Total Photos",
    stat_pending: "Pending Analysis",
    stat_pending_sub: "Ready for Step 2",
    stat_analyzed: "Ready to Plan",
    stat_analyzed_sub: "Ready for Step 3",
    stat_organized: "Organized",
    stat_organized_sub: "Placed in albums",
    stat_albums_fmt: "{active} / {owned} active albums",
    action_labels: {
      "init-login": "Google Sign-In",
      scan: "Scan Library",
      analyze: "Analyze Photos",
      plan: "Build Plan",
      execute: "Apply to Google Photos",
      "sync-albums": "Sync Albums",
      "audit-albums": "Audit Albums",
      doctor: "System Check",
      estimate: "Cost Estimate",
      "backfill-metadata": "Backfill Metadata",
      "geo-enrich": "Geo-Enrich",
      cleanup: "Clean Cache"
    },
    shortcuts_title: "Keyboard Shortcuts",
    shortcuts_items: [
      "/ : Focus search",
      "← / → : Navigate photos",
      "Space : Include or exclude photo",
      "Ctrl + Z : Undo last edit",
      "Shift + Click : Range select",
      "ESC : Close modal or clear selection"
    ],
    empty_plan_title: "No album plan yet",
    empty_plan_desc: "Open the Actions panel to scan your library and build your first plan.",
    empty_plan_cta: "Open Actions Panel",
    empty_filter_title: "No matching photos",
    empty_filter_desc: "Try clearing your search or filters.",
    unassigned_group_title: "Pending Review",
    skip_group_title: "Skipped",
    selected_ratio: "selected",
    item_unit: "photos",
    rename_title: "Rename",
    rename_toast: "Renamed album to \"{title}\"",
    rename_reason: "Album title edited in preview",
    move_group_placeholder: "Move group...",
    moved_group_toast: "Moved {count} photos to \"{title}\"",
    select_all: "Include All",
    clear_all: "Exclude All",
    no_preview: "No preview",
    edited_badge: "Edited",
    move_card_placeholder: "Move...",
    moved_card_toast: "Moved to \"{title}\"",
    show_more: "Show more (+{step})",
    show_all: "Show all ({total})",
    new_album_opt: "+ New album...",
    prompt_new_title: "Enter new album title (no dates, months, or years):",
    date_warning: "Warning: Title may contain a date or year.",
    manual_assigned_reason: "Manually assigned in preview",
    excluded_reason: "Excluded in preview",
    lb_prev: "← Prev",
    lb_next: "Next →",
    lb_close: "Close",
    lb_open_gphotos: "Google Photos ↗",
    lb_shortcuts: "← / → Navigate · Space Toggle · ESC Close",
    lb_album: "Target Album",
    lb_summary: "Description",
    lb_location: "Location",
    lb_file: "File",
    lb_include_btn: "Included in Plan",
    lb_excluded_btn: "Excluded from Plan",
    included_toast: "Included in plan",
    excluded_toast: "Excluded from plan",
    card_select_label: "Select",
    multi_selected_count: "{count} selected",
    multi_move_placeholder: "Move to album...",
    multi_include: "Include",
    multi_exclude: "Exclude",
    multi_clear: "Clear",
    multi_moved_toast: "Moved {count} photos to \"{title}\"",
    scroll_top: "↑ Top",
    filter_labels: {
      all: "All",
      add_to_existing: "Existing",
      create_and_add: "New",
      noise_album: "Noise",
      unassigned_review: "Review",
      skip: "Skipped"
    },
    type_labels: {
      add_to_existing: "Existing Album",
      create_and_add: "New Album",
      noise_album: "Noise",
      unassigned_review: "Review",
      skip: "Skipped"
    },
    archetype_labels: {
      all: "All",
      travel_destination: "Travel",
      event_celebration: "Events",
      people_pets: "People",
      ongoing_theme: "Theme"
    }
  }
};

const T = I18N[UI_LANG === "en" ? "en" : "tr"];
const ARCHETYPE_LABELS = T.archetype_labels;
const PAGE_SIZE = 48;
const DATE_WARN_RE = /\b(19|20)\d{2}\b|\b(ocak|şubat|subat|mart|nisan|mayıs|mayis|haziran|temmuz|ağustos|agustos|eylül|eylul|ekim|kasım|kasim|aralık|aralik|january|february|march|april|may|june|july|august|september|october|november|december)\b/i;

function fmt(template, vars) {
  let out = String(template || "");
  for (const [k, v] of Object.entries(vars || {})) {
    out = out.replaceAll(`{${k}}`, String(v));
  }
  return out;
}

function isWritableType(t) {
  return t === "add_to_existing" || t === "create_and_add" || t === "noise_album";
}

function cleanCaption(it) {
  const loc = (it.location_name || "").trim();
  if (loc) return loc;
  const raw = (it.visual_summary || "").trim();
  const isTech = /^(google fotoğraflar sunucu indeksi|dosya adı ön filtresi|ekran oranı|bulanık kare)/i.test(raw);
  if (raw && !isTech) return raw;
  return (it.file_name || "").trim() || (it.is_video ? "Video" : "");
}

// State
let activeFilter = "all";
let activeArchetype = "all";
let selectedGroupKey = null; // null = All Albums
let searchQuery = "";
let sidebarSearchQuery = "";
let sortMode = "count_desc";
let onlyModified = false;
let onlyExcluded = false;
let onlyLowSim = false;
let onlyJudgeApproved = false;
let hasUnsavedChanges = false;
const collapsedGroups = new Set();
const groupVisibleLimits = new Map();
const undoStack = [];
const selectedKeys = new Set();
let renderedCardOrder = [];
let lastSelectedIdx = null;
let lbGroupItems = [];
let lbIndex = -1;

// Theme (Light-first, crisp SVG icons)
const ICON_MOON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';
const ICON_SUN = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>';

(function initTheme() {
  const saved = localStorage.getItem("gphotos_theme");
  const isDark = saved === "dark";
  document.body.classList.toggle("theme-dark", isDark);
  const btn = document.getElementById("theme-toggle");
  if (btn) {
    btn.innerHTML = isDark ? ICON_SUN : ICON_MOON;
    btn.onclick = () => {
      const darkNow = document.body.classList.toggle("theme-dark");
      localStorage.setItem("gphotos_theme", darkNow ? "dark" : "light");
      btn.innerHTML = darkNow ? ICON_SUN : ICON_MOON;
    };
  }
})();

// Static i18n
(function applyStaticI18n() {
  document.getElementById("app-title").textContent = T.app_title;
  document.getElementById("sidebar-title").textContent = T.sidebar_title;
  document.getElementById("sidebar-search").placeholder = T.sidebar_search;
  document.getElementById("search-input").placeholder = T.search_placeholder;
  document.getElementById("meta-run-id").textContent = "";
  document.getElementById("meta-mode-note").textContent = SERVE_MODE ? T.mode_serve : T.mode_dry;
  document.getElementById("more-filters-btn").textContent = T.view_btn;
  document.getElementById("label-sort").textContent = T.label_sort;
  document.getElementById("label-density").textContent = T.label_density;
  document.getElementById("label-category").textContent = T.label_category;
  document.getElementById("label-quick").textContent = T.label_quick;
  document.getElementById("collapse-all-btn").textContent = T.collapse_all;
  document.getElementById("expand-all-btn").textContent = T.expand_all;
  document.getElementById("reset-filters-btn").textContent = T.reset_filters;
  document.getElementById("toggle-modified").textContent = T.toggle_modified;
  document.getElementById("toggle-excluded").textContent = T.toggle_excluded;
  document.getElementById("toggle-low-sim").textContent = T.toggle_low_sim;
  document.getElementById("toggle-judge").textContent = T.toggle_judge;
  document.getElementById("undo-btn").textContent = T.undo;
  document.getElementById("scroll-top-btn").textContent = T.scroll_top;
  document.getElementById("multi-include-btn").textContent = T.multi_include;
  document.getElementById("multi-exclude-btn").textContent = T.multi_exclude;
  document.getElementById("multi-clear-btn").textContent = T.multi_clear;
  document.getElementById("lb-prev").textContent = T.lb_prev;
  document.getElementById("lb-next").textContent = T.lb_next;
  document.getElementById("lb-close").textContent = T.lb_close;
  document.getElementById("lb-link").textContent = T.lb_open_gphotos;
  document.getElementById("lb-shortcuts-hint").textContent = T.lb_shortcuts;
  document.getElementById("shortcuts-title").textContent = T.shortcuts_title;

  const scList = document.getElementById("shortcuts-list");
  scList.textContent = "";
  for (const line of T.shortcuts_items) {
    const li = document.createElement("li");
    li.textContent = line;
    scList.appendChild(li);
  }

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
    btn.textContent = ARCHETYPE_LABELS[btn.dataset.archetype] || btn.dataset.archetype;
  });

  if (SERVE_MODE) {
    document.getElementById("main-tabs").style.display = "inline-flex";
    document.getElementById("tab-albums-btn").textContent = T.sidebar_title;
    document.getElementById("jobs-btn-label").textContent = T.jobs_btn;
    const statusBtn = document.getElementById("status-btn");
    const saveBtn = document.getElementById("save-server-btn");
    statusBtn.style.display = "inline-flex";
    statusBtn.textContent = T.status_btn;
    saveBtn.style.display = "inline-flex";
    saveBtn.textContent = T.save_server;
  }

  document.getElementById("jobs-modal-title").textContent = T.jobs_modal_title;
  document.getElementById("jobs-modal-sub").textContent = T.jobs_modal_sub;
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
  document.getElementById("job-run-login").textContent = T.jobs_login_btn;
  document.getElementById("job-run-sync").textContent = T.jobs_sync_btn;
  document.getElementById("job-run-audit").textContent = T.jobs_audit_btn;
  document.getElementById("job-run-doctor").textContent = T.jobs_doctor_btn;
  document.getElementById("job-run-estimate").textContent = T.jobs_estimate_btn;
  document.getElementById("job-run-backfill").textContent = T.jobs_backfill_btn;
  document.getElementById("job-run-geo").textContent = T.jobs_geo_btn;
  document.getElementById("job-run-cleanup").textContent = T.jobs_cleanup_btn;
  document.getElementById("jobs-log-title").textContent = T.jobs_log_title;
  document.getElementById("jobs-copy-log").textContent = T.jobs_copy_btn;
  document.getElementById("stat-lbl-total").textContent = T.stat_total;
  document.getElementById("stat-lbl-pending").textContent = T.stat_pending;
  document.getElementById("stat-sub-pending").textContent = T.stat_pending_sub;
  document.getElementById("stat-lbl-analyzed").textContent = T.stat_analyzed;
  document.getElementById("stat-sub-analyzed").textContent = T.stat_analyzed_sub;
  document.getElementById("stat-lbl-organized").textContent = T.stat_organized;
  document.getElementById("stat-sub-organized").textContent = T.stat_organized_sub;
})();

function showToast(msg) {
  const c = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  c.appendChild(el);
  window.setTimeout(() => el.remove(), 2600);
}

function pushUndoSnapshot() {
  const snap = ITEMS.map(it => ({
    action_type: it.action_type,
    target_album_title: it.target_album_title,
    target_album_key: it.target_album_key,
    included: it.included,
    reason: it.reason,
    user_modified: it.user_modified
  }));
  undoStack.push(snap);
  if (undoStack.length > 40) undoStack.shift();
  hasUnsavedChanges = true;
  document.getElementById("undo-btn").disabled = false;
  const sb = document.getElementById("save-server-btn");
  if (sb) sb.disabled = false;
}

function undoLastAction() {
  if (!undoStack.length) return;
  const snap = undoStack.pop();
  snap.forEach((s, i) => Object.assign(ITEMS[i], s));
  document.getElementById("undo-btn").disabled = undoStack.length === 0;
  showToast(T.undo_toast);
  renderAll();
}

function findAlbumMeta(title) {
  const low = (title || "").trim().toLowerCase();
  return AVAILABLE_ALBUMS.find(a => a.title.toLowerCase() === low) || null;
}

function assignItemToAlbum(item, targetTitle) {
  const cleanTitle = (targetTitle || "").trim();
  if (!cleanTitle) return;
  const existing = findAlbumMeta(cleanTitle);
  if (existing) {
    if (existing.kind === "existing") {
      item.action_type = "add_to_existing";
      item.target_album_key = existing.album_media_key || null;
    } else if (existing.kind === "noise") {
      item.action_type = "noise_album";
      item.target_album_key = existing.album_media_key || null;
    } else {
      item.action_type = "create_and_add";
      item.target_album_key = null;
    }
    item.target_album_title = existing.title;
  } else {
    item.action_type = "create_and_add";
    item.target_album_title = cleanTitle;
    item.target_album_key = null;
    AVAILABLE_ALBUMS.push({ title: cleanTitle, album_media_key: null, kind: "new" });
  }
  item.included = true;
  item.user_modified = true;
  item.reason = T.manual_assigned_reason;
}

function promptNewAlbumTitle(defaultVal) {
  const val = window.prompt(T.prompt_new_title, defaultVal || "");
  if (val === null) return null;
  const trimmed = val.trim();
  if (!trimmed) return null;
  if (DATE_WARN_RE.test(trimmed)) {
    window.alert(T.date_warning);
  }
  return trimmed;
}

function buildAlbumSelect(currentTitle, placeholder, onChoose, className) {
  const sel = document.createElement("select");
  if (className) sel.className = className;
  const opt0 = document.createElement("option");
  opt0.value = "";
  opt0.textContent = placeholder;
  sel.appendChild(opt0);

  for (const alb of AVAILABLE_ALBUMS) {
    const opt = document.createElement("option");
    opt.value = alb.title;
    opt.textContent = alb.title;
    if (currentTitle && alb.title.toLowerCase() === currentTitle.toLowerCase()) {
      opt.selected = true;
    }
    sel.appendChild(opt);
  }

  const optNew = document.createElement("option");
  optNew.value = "__NEW__";
  optNew.textContent = T.new_album_opt;
  sel.appendChild(optNew);

  sel.onchange = () => {
    const val = sel.value;
    if (!val) return;
    if (val === "__NEW__") {
      const created = promptNewAlbumTitle("");
      if (!created) {
        sel.value = currentTitle || "";
        return;
      }
      onChoose(created);
      return;
    }
    onChoose(val);
  };
  return sel;
}

function buildAllGroups(filteredItems) {
  const map = new Map();
  for (const it of filteredItems) {
    let title = it.target_album_title || "";
    if (!title) {
      title = it.action_type === "unassigned_review" ? T.unassigned_group_title : T.skip_group_title;
    }
    const key = it.action_type + "::" + title;
    if (!map.has(key)) {
      map.set(key, { key, action_type: it.action_type, title, items: [] });
    }
    map.get(key).items.push(it);
  }
  const list = Array.from(map.values());
  if (sortMode === "title_asc") {
    list.sort((a, b) => a.title.localeCompare(b.title, UI_LANG));
  } else {
    list.sort((a, b) => b.items.length - a.items.length || a.title.localeCompare(b.title, UI_LANG));
  }
  if (sortMode === "sim_asc" || sortMode === "sim_desc") {
    for (const g of list) {
      g.items.sort((a, b) => {
        const sa = a.similarity_score ?? -1;
        const sb = b.similarity_score ?? -1;
        return sortMode === "sim_asc" ? sa - sb : sb - sa;
      });
    }
  }
  return list;
}

function getFilteredItems() {
  const q = searchQuery.trim().toLowerCase();
  return ITEMS.filter((it) => {
    if (activeFilter !== "all" && it.action_type !== activeFilter) return false;
    if (activeArchetype !== "all" && (it.archetype || "") !== activeArchetype) return false;
    if (onlyModified && !it.user_modified) return false;
    if (onlyExcluded && !(isWritableType(it.action_type) && !it.included)) return false;
    if (onlyLowSim && (it.similarity_score === null || it.similarity_score === undefined || Number(it.similarity_score) >= 0.78)) return false;
    if (onlyJudgeApproved && !(it.reason || "").toLowerCase().includes("judge") && !(it.reason || "").toLowerCase().includes("hakem")) return false;
    if (q) {
      const hay = [it.target_album_title, it.visual_summary, it.file_name, it.location_name, it.media_key].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function updateSummaryAndCounts() {
  let writable = 0;
  const counts = { all: ITEMS.length, add_to_existing: 0, create_and_add: 0, noise_album: 0, unassigned_review: 0, skip: 0 };
  for (const it of ITEMS) {
    if (counts[it.action_type] !== undefined) counts[it.action_type]++;
    if (isWritableType(it.action_type) && it.included) writable++;
  }
  const summaryEl = document.getElementById("summary-inline");
  summaryEl.textContent = ITEMS.length > 0
    ? fmt(T.summary_inline, { writable, total: ITEMS.length })
    : T.summary_empty;

  document.querySelectorAll("#filter-buttons button[data-filter]").forEach((btn) => {
    const f = btn.dataset.filter;
    const base = T.filter_labels[f] || f;
    const c = counts[f] || 0;
    btn.textContent = c > 0 ? `${base} (${c})` : base;
    btn.classList.toggle("is-empty", f !== "all" && c === 0);
  });
}

function renderSidebar(groups) {
  const listEl = document.getElementById("sidebar-list");
  const countEl = document.getElementById("sidebar-group-count");
  countEl.textContent = String(groups.length);
  listEl.textContent = "";

  const allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.className = "nav-item" + (selectedGroupKey === null ? " active" : "");
  const allLabel = document.createElement("span");
  allLabel.className = "nav-item-label";
  const allText = document.createElement("span");
  allText.className = "nav-item-text";
  allText.textContent = T.sidebar_all_albums;
  allLabel.appendChild(allText);
  const allCnt = document.createElement("span");
  allCnt.className = "nav-count";
  allCnt.textContent = String(groups.reduce((s, g) => s + g.items.length, 0));
  allBtn.append(allLabel, allCnt);
  allBtn.onclick = () => {
    selectedGroupKey = null;
    renderAll();
  };
  listEl.appendChild(allBtn);

  const sq = sidebarSearchQuery.trim().toLowerCase();
  for (const g of groups) {
    if (sq && !g.title.toLowerCase().includes(sq)) continue;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "nav-item" + (selectedGroupKey === g.key ? " active" : "");
    const left = document.createElement("span");
    left.className = "nav-item-label";
    const dot = document.createElement("span");
    dot.className = "nav-dot " + g.action_type;
    const txt = document.createElement("span");
    txt.className = "nav-item-text";
    txt.textContent = g.title;
    left.append(dot, txt);
    const cnt = document.createElement("span");
    cnt.className = "nav-count";
    cnt.textContent = String(g.items.length);
    btn.append(left, cnt);
    btn.onclick = () => {
      selectedGroupKey = selectedGroupKey === g.key ? null : g.key;
      renderAll();
    };
    listEl.appendChild(btn);
  }
}

function updateMultiSelectBar() {
  const bar = document.getElementById("multi-select-bar");
  const n = selectedKeys.size;
  bar.classList.toggle("visible", n > 0);
  if (!n) return;
  document.getElementById("multi-select-count").textContent = fmt(T.multi_selected_count, { count: n });
  const slot = document.getElementById("multi-select-move-slot");
  slot.textContent = "";
  slot.appendChild(
    buildAlbumSelect("", T.multi_move_placeholder, (targetTitle) => {
      pushUndoSnapshot();
      let moved = 0;
      for (const it of ITEMS) {
        if (selectedKeys.has(it.media_key)) {
          assignItemToAlbum(it, targetTitle);
          moved++;
        }
      }
      selectedKeys.clear();
      lastSelectedIdx = null;
      showToast(fmt(T.multi_moved_toast, { count: moved, title: targetTitle }));
      renderAll();
    }, "album-select-inline")
  );
}

function renderAll() {
  updateSummaryAndCounts();
  updateMultiSelectBar();
  const container = document.getElementById("main-container");
  container.textContent = "";
  renderedCardOrder = [];

  if (ITEMS.length === 0) {
    renderSidebar([]);
    const empty = document.createElement("div");
    empty.className = "empty-card";
    const h2 = document.createElement("h2");
    h2.textContent = T.empty_plan_title;
    const p = document.createElement("p");
    p.textContent = T.empty_plan_desc;
    empty.append(h2, p);
    if (SERVE_MODE) {
      const cta = document.createElement("button");
      cta.type = "button";
      cta.className = "btn btn-primary";
      cta.textContent = T.empty_plan_cta;
      cta.onclick = () => document.getElementById("jobs-btn").click();
      empty.appendChild(cta);
    }
    container.appendChild(empty);
    return;
  }

  const filtered = getFilteredItems();
  const allGroups = buildAllGroups(filtered);
  if (selectedGroupKey && !allGroups.some(g => g.key === selectedGroupKey)) {
    selectedGroupKey = null;
  }
  renderSidebar(allGroups);

  const visibleGroups = selectedGroupKey
    ? allGroups.filter(g => g.key === selectedGroupKey)
    : allGroups;

  if (visibleGroups.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-card";
    const h2 = document.createElement("h2");
    h2.textContent = T.empty_filter_title;
    const p = document.createElement("p");
    p.textContent = T.empty_filter_desc;
    empty.append(h2, p);
    container.appendChild(empty);
    return;
  }

  for (const grp of visibleGroups) {
    const isCollapsed = selectedGroupKey === null && collapsedGroups.has(grp.key);
    const sec = document.createElement("section");
    sec.className = "album-section" + (isCollapsed ? " collapsed" : "");

    const head = document.createElement("div");
    head.className = "album-head";

    const left = document.createElement("div");
    left.className = "album-head-left";
    const colBtn = document.createElement("button");
    colBtn.type = "button";
    colBtn.className = "collapse-icon";
    colBtn.textContent = isCollapsed ? "▸" : "▾";
    const titleEl = document.createElement("h2");
    titleEl.className = "album-title";
    titleEl.textContent = grp.title;
    const pill = document.createElement("span");
    pill.className = "type-pill " + grp.action_type;
    pill.textContent = T.type_labels[grp.action_type] || grp.action_type;
    const countEl = document.createElement("span");
    countEl.className = "album-count";
    if (isWritableType(grp.action_type)) {
      const selCount = grp.items.filter(x => x.included).length;
      countEl.textContent = `${selCount} / ${grp.items.length} ${T.selected_ratio}`;
    } else {
      countEl.textContent = `${grp.items.length} ${T.item_unit}`;
    }
    left.append(colBtn, titleEl, pill, countEl);
    const scored = grp.items.filter(x => x.similarity_score !== null && x.similarity_score !== undefined);
    if (scored.length > 0) {
      const avg = scored.reduce((s, x) => s + Number(x.similarity_score), 0) / scored.length;
      const avgEl = document.createElement("span");
      avgEl.className = "group-avg-sim album-count";
      avgEl.textContent = `· %${Math.round(avg * 100)}`;
      left.appendChild(avgEl);
    }
    left.onclick = () => {
      if (selectedGroupKey !== null) return;
      if (collapsedGroups.has(grp.key)) collapsedGroups.delete(grp.key);
      else collapsedGroups.add(grp.key);
      renderAll();
    };

    const actions = document.createElement("div");
    actions.className = "album-head-actions";

    if (grp.action_type === "create_and_add") {
      const btnRename = document.createElement("button");
      btnRename.type = "button";
      btnRename.className = "btn btn-ghost btn-sm";
      btnRename.textContent = T.rename_title;
      btnRename.onclick = () => {
        const renamed = promptNewAlbumTitle(grp.title);
        if (!renamed || renamed === grp.title) return;
        pushUndoSnapshot();
        const oldLower = grp.title.toLowerCase();
        const targetItems = ITEMS.filter(x => x.action_type === "create_and_add" && (x.target_album_title || "") === grp.title);
        const idx = AVAILABLE_ALBUMS.findIndex(a => a.title.toLowerCase() === oldLower && a.kind === "new");
        if (idx !== -1) AVAILABLE_ALBUMS.splice(idx, 1);
        for (const it of targetItems) {
          const wasIncluded = it.included;
          assignItemToAlbum(it, renamed);
          it.included = wasIncluded;
          it.reason = T.rename_reason;
        }
        showToast(fmt(T.rename_toast, { title: renamed }));
        renderAll();
      };
      actions.appendChild(btnRename);
    }

    actions.appendChild(
      buildAlbumSelect("", T.move_group_placeholder, (targetTitle) => {
        pushUndoSnapshot();
        for (const it of grp.items) assignItemToAlbum(it, targetTitle);
        showToast(fmt(T.moved_group_toast, { count: grp.items.length, title: targetTitle }));
        renderAll();
      }, "album-select-inline bulk-move-select")
    );

    if (isWritableType(grp.action_type)) {
      const btnAll = document.createElement("button");
      btnAll.type = "button";
      btnAll.className = "btn btn-ghost btn-sm";
      btnAll.textContent = T.select_all;
      btnAll.onclick = () => {
        pushUndoSnapshot();
        for (const it of grp.items) it.included = true;
        renderAll();
      };
      const btnNone = document.createElement("button");
      btnNone.type = "button";
      btnNone.className = "btn btn-ghost btn-sm";
      btnNone.textContent = T.clear_all;
      btnNone.onclick = () => {
        pushUndoSnapshot();
        for (const it of grp.items) it.included = false;
        renderAll();
      };
      actions.append(btnAll, btnNone);
    }

    head.append(left, actions);
    sec.appendChild(head);

    if (!isCollapsed) {
      const limit = groupVisibleLimits.get(grp.key) || PAGE_SIZE;
      const shown = grp.items.slice(0, limit);
      const grid = document.createElement("div");
      grid.className = "photo-grid";

      shown.forEach((it, itemPos) => {
        const globalPos = renderedCardOrder.length;
        renderedCardOrder.push(it.media_key);
        const writable = isWritableType(it.action_type);
        const isMulti = selectedKeys.has(it.media_key);

        const card = document.createElement("article");
        card.className = "photo-card" + (writable && !it.included ? " excluded" : "") + (isMulti ? " multi-selected" : "");

        const frame = document.createElement("div");
        frame.className = "photo-frame";
        if (it.img_src) {
          const img = document.createElement("img");
          img.loading = "lazy";
          img.src = it.img_src;
          img.alt = cleanCaption(it) || it.media_key;
          frame.appendChild(img);
        } else {
          const ph = document.createElement("div");
          ph.className = "photo-placeholder";
          ph.textContent = it.file_name || T.no_preview;
          frame.appendChild(ph);
        }

        const selChip = document.createElement("label");
        selChip.className = "card-select-chip";
        const selCb = document.createElement("input");
        selCb.type = "checkbox";
        selCb.checked = isMulti;
        selChip.onclick = (e) => e.stopPropagation();
        selCb.onclick = (e) => {
          e.stopPropagation();
          const want = selCb.checked;
          if (e.shiftKey && lastSelectedIdx !== null) {
            const a = Math.min(lastSelectedIdx, globalPos);
            const b = Math.max(lastSelectedIdx, globalPos);
            for (let k = a; k <= b; k++) {
              if (want) selectedKeys.add(renderedCardOrder[k]);
              else selectedKeys.delete(renderedCardOrder[k]);
            }
          } else {
            if (want) selectedKeys.add(it.media_key);
            else selectedKeys.delete(it.media_key);
          }
          lastSelectedIdx = globalPos;
          renderAll();
        };
        selChip.append(selCb, T.card_select_label);
        frame.appendChild(selChip);

        if (writable) {
          const incBtn = document.createElement("button");
          incBtn.type = "button";
          incBtn.className = "card-include-btn";
          incBtn.textContent = it.included ? "✓" : "✕";
          incBtn.title = it.included ? T.lb_include_btn : T.lb_excluded_btn;
          incBtn.onclick = (e) => {
            e.stopPropagation();
            pushUndoSnapshot();
            it.included = !it.included;
            renderAll();
          };
          frame.appendChild(incBtn);
        }

        if (it.is_video) {
          const tag = document.createElement("span");
          tag.className = "card-tag-bottom";
          tag.textContent = "VIDEO";
          frame.appendChild(tag);
        }
        if (it.user_modified) {
          const ed = document.createElement("span");
          ed.className = "card-edited-dot";
          ed.textContent = T.edited_badge;
          frame.appendChild(ed);
        }

        frame.onclick = () => openLightbox(it, grp.items, itemPos);

        const foot = document.createElement("div");
        foot.className = "card-foot";
        const cap = document.createElement("span");
        cap.className = "card-caption";
        cap.textContent = cleanCaption(it);
        const moveSel = buildAlbumSelect(
          "",
          T.move_card_placeholder,
          (targetTitle) => {
            pushUndoSnapshot();
            assignItemToAlbum(it, targetTitle);
            showToast(fmt(T.moved_card_toast, { title: targetTitle }));
            renderAll();
          },
          "card-move-select"
        );
        foot.append(cap, moveSel);

        card.append(frame, foot);
        grid.appendChild(card);
      });

      sec.appendChild(grid);

      if (grp.items.length > shown.length) {
        const moreBar = document.createElement("div");
        moreBar.className = "load-more-bar";
        const rem = grp.items.length - shown.length;
        const step = Math.min(PAGE_SIZE, rem);
        const btnMore = document.createElement("button");
        btnMore.type = "button";
        btnMore.className = "btn btn-soft btn-sm";
        btnMore.textContent = fmt(T.show_more, { step });
        btnMore.onclick = () => {
          groupVisibleLimits.set(grp.key, limit + PAGE_SIZE);
          renderAll();
        };
        const btnAllItems = document.createElement("button");
        btnAllItems.type = "button";
        btnAllItems.className = "btn btn-ghost btn-sm";
        btnAllItems.textContent = fmt(T.show_all, { total: grp.items.length });
        btnAllItems.onclick = () => {
          groupVisibleLimits.set(grp.key, grp.items.length);
          renderAll();
        };
        moreBar.append(btnMore, btnAllItems);
        sec.appendChild(moreBar);
      }
    }

    container.appendChild(sec);
  }
}

// Lightbox
function openLightbox(item, groupItems, index) {
  lbGroupItems = groupItems || [item];
  lbIndex = typeof index === "number" ? index : 0;
  renderLightboxCurrent();
  document.getElementById("lightbox").classList.add("open");
}

function renderLightboxCurrent() {
  const it = lbGroupItems[lbIndex];
  if (!it) return;
  document.getElementById("lb-img").src = it.img_src || "";
  document.getElementById("lb-counter").textContent = `${lbIndex + 1} / ${lbGroupItems.length}`;
  document.getElementById("lb-prev").disabled = lbIndex <= 0;
  document.getElementById("lb-next").disabled = lbIndex >= lbGroupItems.length - 1;
  const stPrev = document.getElementById("lb-stage-prev");
  const stNext = document.getElementById("lb-stage-next");
  if (stPrev) stPrev.disabled = lbIndex <= 0;
  if (stNext) stNext.disabled = lbIndex >= lbGroupItems.length - 1;
  document.getElementById("lb-link").href = it.google_photos_url || "#";

  const actBox = document.getElementById("lb-quick-actions");
  actBox.textContent = "";
  const moveSel = buildAlbumSelect(
    it.target_album_title || "",
    T.move_card_placeholder,
    (targetTitle) => {
      pushUndoSnapshot();
      assignItemToAlbum(it, targetTitle);
      showToast(fmt(T.moved_card_toast, { title: targetTitle }));
      renderAll();
      renderLightboxCurrent();
    },
    "field-select"
  );
  actBox.appendChild(moveSel);

  if (isWritableType(it.action_type)) {
    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = it.included ? "btn btn-soft btn-sm" : "btn btn-danger btn-sm";
    toggleBtn.textContent = it.included ? T.lb_include_btn : T.lb_excluded_btn;
    toggleBtn.onclick = () => {
      pushUndoSnapshot();
      it.included = !it.included;
      showToast(it.included ? T.included_toast : T.excluded_toast);
      renderAll();
      renderLightboxCurrent();
    };
    actBox.appendChild(toggleBtn);
  }

  const metaBox = document.getElementById("lb-meta");
  metaBox.textContent = "";
  const rows = [
    [T.lb_album, it.target_album_title || T.unassigned_group_title],
    [T.lb_summary, cleanCaption(it) || "-"],
    [T.lb_location, it.location_name || "-"],
    [T.lb_file, it.file_name || "-"]
  ];
  for (const [label, val] of rows) {
    const row = document.createElement("div");
    row.className = "lb-meta-item";
    const strong = document.createElement("strong");
    strong.textContent = label;
    const span = document.createElement("span");
    span.textContent = val;
    row.append(strong, span);
    metaBox.appendChild(row);
  }
}

document.getElementById("lb-prev").onclick = () => { if (lbIndex > 0) { lbIndex--; renderLightboxCurrent(); } };
document.getElementById("lb-next").onclick = () => { if (lbIndex < lbGroupItems.length - 1) { lbIndex++; renderLightboxCurrent(); } };
document.getElementById("lb-stage-prev").onclick = () => { if (lbIndex > 0) { lbIndex--; renderLightboxCurrent(); } };
document.getElementById("lb-stage-next").onclick = () => { if (lbIndex < lbGroupItems.length - 1) { lbIndex++; renderLightboxCurrent(); } };
document.getElementById("lb-close").onclick = () => document.getElementById("lightbox").classList.remove("open");
document.getElementById("lightbox").onclick = (e) => { if (e.target.id === "lightbox") e.target.classList.remove("open"); };

// Multi-select buttons
document.getElementById("multi-include-btn").onclick = () => {
  pushUndoSnapshot();
  for (const it of ITEMS) if (selectedKeys.has(it.media_key) && isWritableType(it.action_type)) it.included = true;
  selectedKeys.clear();
  renderAll();
};
document.getElementById("multi-exclude-btn").onclick = () => {
  pushUndoSnapshot();
  for (const it of ITEMS) if (selectedKeys.has(it.media_key) && isWritableType(it.action_type)) it.included = false;
  selectedKeys.clear();
  renderAll();
};
document.getElementById("multi-clear-btn").onclick = () => {
  selectedKeys.clear();
  lastSelectedIdx = null;
  renderAll();
};

// Header & toolbar bindings
document.getElementById("sidebar-toggle").onclick = () => {
  document.getElementById("album-sidebar").classList.toggle("hidden");
};
document.getElementById("undo-btn").onclick = undoLastAction;

let searchTimer = null;
document.getElementById("search-input").addEventListener("input", (e) => {
  window.clearTimeout(searchTimer);
  const val = e.target.value;
  searchTimer = window.setTimeout(() => { searchQuery = val; renderAll(); }, 120);
});
document.getElementById("sidebar-search").addEventListener("input", (e) => {
  sidebarSearchQuery = e.target.value;
  renderAll();
});

document.getElementById("filter-buttons").addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-filter]");
  if (!btn) return;
  activeFilter = btn.dataset.filter;
  document.querySelectorAll("#filter-buttons button").forEach(b => b.classList.toggle("active", b === btn));
  renderAll();
});

document.getElementById("archetype-buttons").addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-archetype]");
  if (!btn) return;
  activeArchetype = btn.dataset.archetype;
  document.querySelectorAll("#archetype-buttons button").forEach(b => b.classList.toggle("active", b === btn));
  renderAll();
});

document.getElementById("sort-select").onchange = (e) => { sortMode = e.target.value; renderAll(); };
document.getElementById("density-select").onchange = (e) => {
  document.documentElement.style.setProperty("--card-min", e.target.value + "px");
};
document.getElementById("toggle-modified").onclick = (e) => { onlyModified = !onlyModified; e.currentTarget.classList.toggle("active", onlyModified); renderAll(); };
document.getElementById("toggle-excluded").onclick = (e) => { onlyExcluded = !onlyExcluded; e.currentTarget.classList.toggle("active", onlyExcluded); renderAll(); };
document.getElementById("toggle-low-sim").onclick = (e) => { onlyLowSim = !onlyLowSim; e.currentTarget.classList.toggle("active", onlyLowSim); renderAll(); };
document.getElementById("toggle-judge").onclick = (e) => { onlyJudgeApproved = !onlyJudgeApproved; e.currentTarget.classList.toggle("active", onlyJudgeApproved); renderAll(); };

document.getElementById("collapse-all-btn").onclick = () => {
  selectedGroupKey = null;
  for (const g of buildAllGroups(getFilteredItems())) collapsedGroups.add(g.key);
  renderAll();
};
document.getElementById("expand-all-btn").onclick = () => {
  collapsedGroups.clear();
  renderAll();
};
document.getElementById("reset-filters-btn").onclick = () => {
  activeFilter = "all";
  activeArchetype = "all";
  selectedGroupKey = null;
  onlyModified = false;
  onlyExcluded = false;
  onlyLowSim = false;
  onlyJudgeApproved = false;
  searchQuery = "";
  document.getElementById("search-input").value = "";
  document.querySelectorAll("#filter-buttons button").forEach(b => b.classList.toggle("active", b.dataset.filter === "all"));
  document.querySelectorAll("#archetype-buttons button").forEach(b => b.classList.toggle("active", b.dataset.archetype === "all"));
  ["toggle-modified", "toggle-excluded", "toggle-low-sim", "toggle-judge"].forEach(id => document.getElementById(id).classList.remove("active"));
  renderAll();
};

const moreBtn = document.getElementById("more-filters-btn");
const morePop = document.getElementById("more-filters-popover");
moreBtn.onclick = (e) => { e.stopPropagation(); morePop.classList.toggle("open"); };
document.addEventListener("click", (e) => {
  if (morePop.classList.contains("open") && !e.target.closest(".popover-anchor")) morePop.classList.remove("open");
});

const scModal = document.getElementById("shortcuts-modal");
document.getElementById("shortcuts-btn").onclick = () => scModal.classList.toggle("open");
document.getElementById("shortcuts-close").onclick = () => scModal.classList.remove("open");
scModal.onclick = (e) => { if (e.target === scModal) scModal.classList.remove("open"); };

document.addEventListener("keydown", (e) => {
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  const inInput = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  const jobsModalEl = document.getElementById("jobs-modal");
  const lbEl = document.getElementById("lightbox");

  if (e.key === "Escape") {
    if (scModal.classList.contains("open")) { scModal.classList.remove("open"); return; }
    if (lbEl.classList.contains("open")) { lbEl.classList.remove("open"); return; }
    if (selectedKeys.size > 0) { selectedKeys.clear(); lastSelectedIdx = null; renderAll(); return; }
  }
  if (inInput) return;
  if (e.key === "/") {
    e.preventDefault();
    const s = document.getElementById("search-input");
    s.focus();
    s.select();
    return;
  }
  if (e.key === "?") { e.preventDefault(); scModal.classList.toggle("open"); return; }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); undoLastAction(); return; }
  if (!lbEl.classList.contains("open")) return;
  if (e.key === "ArrowLeft" && lbIndex > 0) { e.preventDefault(); lbIndex--; renderLightboxCurrent(); }
  else if (e.key === "ArrowRight" && lbIndex < lbGroupItems.length - 1) { e.preventDefault(); lbIndex++; renderLightboxCurrent(); }
  else if (e.key === " ") {
    const it = lbGroupItems[lbIndex];
    if (it && isWritableType(it.action_type)) {
      e.preventDefault();
      pushUndoSnapshot();
      it.included = !it.included;
      showToast(it.included ? T.included_toast : T.excluded_toast);
      renderAll();
      renderLightboxCurrent();
    }
  }
});

window.addEventListener("scroll", () => {
  document.getElementById("scroll-top-btn").classList.toggle("visible", window.scrollY > 360);
});
document.getElementById("scroll-top-btn").onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });
window.addEventListener("beforeunload", (e) => {
  if (hasUnsavedChanges) { e.preventDefault(); e.returnValue = ""; }
});

// Export & Save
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
    if (isWritableType(it.action_type)) assignedKeys.add(it.media_key);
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
    return { ...u, photo_count: remKeys.length, media_keys: remKeys };
  }).filter(u => u.photo_count > 0);
  return {
    plan_run_id: PLAN_META.plan_run_id,
    generated_at: PLAN_META.generated_at,
    total_photos: exportedActions.length,
    actions: exportedActions,
    unassigned_review: remainingUnassigned
  };
}

if (SERVE_MODE) {
  const saveBtn = document.getElementById("save-server-btn");
  saveBtn.disabled = true;
  saveBtn.onclick = async () => {
    saveBtn.disabled = true;
    saveBtn.textContent = T.saving_server;
    try {
      const resp = await fetch("/api/save-plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildExportDoc())
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || ("HTTP " + resp.status));
      hasUnsavedChanges = false;
      showToast(T.saved_server_toast);
    } catch (err) {
      window.alert(T.save_server_err + (err && err.message ? err.message : String(err)));
    } finally {
      saveBtn.disabled = !hasUnsavedChanges;
      saveBtn.textContent = T.save_server;
    }
  };

  const statusBtn = document.getElementById("status-btn");
  const statusDrawer = document.getElementById("status-drawer");
  statusBtn.onclick = async () => {
    if (statusDrawer.style.display !== "none") { statusDrawer.style.display = "none"; return; }
    try {
      const resp = await fetch("/api/status");
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || "HTTP error");
      const st = data.stats || {};
      const by = st.photos_by_status || {};
      statusDrawer.textContent = "";
      [
        `Toplam: ${st.total_photos ?? 0}`,
        `Analiz: ${by.analyzed ?? 0}`,
        `Düzenlendi: ${by.organized ?? 0}`,
        `Bekleyen: ${by.pending ?? 0}`,
        `Albümler: ${st.eligible_owned_albums ?? 0}/${st.owned_albums ?? 0}`
      ].forEach((text) => {
        const s = document.createElement("span");
        s.textContent = text;
        statusDrawer.appendChild(s);
      });
      statusDrawer.style.display = "flex";
    } catch (err) {
      showToast(String(err));
    }
  };

  // Control Center (Full-page view switcher)
  const albumsView = document.getElementById("albums-view");
  const jobsView = document.getElementById("jobs-modal");
  const tabAlbumsBtn = document.getElementById("tab-albums-btn");
  const jobsBtn = document.getElementById("jobs-btn");
  const liveDot = document.getElementById("jobs-live-dot");
  const cancelBtn = document.getElementById("jobs-cancel-btn");
  const statusPill = document.getElementById("jobs-status-pill");
  const logBox = document.getElementById("jobs-log-box");
  const logMeta = document.getElementById("jobs-log-meta");
  const confirmCb = document.getElementById("job-execute-confirm");
  const execBtn = document.getElementById("job-run-execute");
  const allJobBtns = [
    "job-run-scan", "job-run-analyze", "job-run-plan", "job-run-execute",
    "job-run-login", "job-run-sync", "job-run-audit", "job-run-doctor", "job-run-estimate",
    "job-run-backfill", "job-run-geo", "job-run-cleanup"
  ].map(id => document.getElementById(id));

  let pollTimer = null;
  let lastCompletedId = null;

  const showView = (which) => {
    const isJobs = which === "jobs";
    albumsView.style.display = isJobs ? "none" : "flex";
    jobsView.style.display = isJobs ? "block" : "none";
    document.getElementById("sidebar-toggle").style.display = isJobs ? "none" : "inline-flex";
    document.getElementById("status-btn").style.display = isJobs ? "none" : "inline-flex";
    document.getElementById("undo-btn").style.display = isJobs ? "none" : "inline-flex";
    document.getElementById("save-server-btn").style.display = isJobs ? "none" : "inline-flex";
    tabAlbumsBtn.classList.toggle("active", !isJobs);
    tabAlbumsBtn.setAttribute("aria-selected", String(!isJobs));
    jobsBtn.classList.toggle("active", isJobs);
    jobsBtn.setAttribute("aria-selected", String(isJobs));
    if (isJobs) {
      if (hasUnsavedChanges) showToast(T.unsaved_switch_hint);
      refreshJobs();
      refreshOpsStats();
    }
  };

  function applyRecommendedStep(totalPhotos, pendingCount, analyzedCount) {
    let rec = "scan";
    if (totalPhotos === 0) rec = "scan";
    else if (pendingCount > 0) rec = "analyze";
    else if (analyzedCount > 0 && ITEMS.length === 0) rec = "plan";
    else if (ITEMS.some(it => isWritableType(it.action_type) && it.included)) rec = "execute";
    else if (analyzedCount > 0) rec = "plan";

    document.querySelectorAll(".step-card[data-step-action]").forEach((card) => {
      const isRec = card.dataset.stepAction === rec;
      card.classList.toggle("is-recommended", isRec);
      const existing = card.querySelector(".rec-badge");
      if (isRec && !existing) {
        const badge = document.createElement("span");
        badge.className = "rec-badge";
        badge.textContent = T.recommended_badge;
        const top = card.querySelector(".step-top");
        if (top) top.appendChild(badge);
      } else if (!isRec && existing) {
        existing.remove();
      }
    });
  }

  async function refreshOpsStats() {
    try {
      const resp = await fetch("/api/status");
      const data = await resp.json();
      if (!resp.ok || !data.ok) return;
      const st = data.stats || {};
      const by = st.photos_by_status || {};
      const total = Number(st.total_photos ?? 0);
      const pending = Number(by.pending ?? 0);
      const analyzed = Number(by.analyzed ?? 0);
      const organized = Number(by.organized ?? 0);
      document.getElementById("stat-val-total").textContent = total.toLocaleString(UI_LANG);
      document.getElementById("stat-sub-albums").textContent = fmt(T.stat_albums_fmt, {
        active: st.eligible_owned_albums ?? 0,
        owned: st.owned_albums ?? 0
      });
      document.getElementById("stat-val-pending").textContent = pending.toLocaleString(UI_LANG);
      document.getElementById("stat-val-analyzed").textContent = analyzed.toLocaleString(UI_LANG);
      document.getElementById("stat-val-organized").textContent = organized.toLocaleString(UI_LANG);
      applyRecommendedStep(total, pending, analyzed);
    } catch (_) {
      // ignore transient errors
    }
  }

  const syncExecBtn = (running) => { execBtn.disabled = running || !confirmCb.checked; };
  confirmCb.onchange = () => syncExecBtn(statusPill.classList.contains("running"));

  let wasRunning = false;
  const renderJobSnap = (snap) => {
    const active = snap.active_job || null;
    const job = active || snap.last_job || null;
    const running = Boolean(active);

    for (const b of allJobBtns) if (b !== execBtn) b.disabled = running;
    syncExecBtn(running);
    cancelBtn.style.display = running ? "inline-flex" : "none";
    liveDot.style.display = running ? "inline-block" : "none";
    const progBar = document.getElementById("jobs-progress-bar");
    if (progBar) progBar.style.display = running ? "block" : "none";

    document.querySelectorAll(".step-card[data-step-action]").forEach((card) => {
      card.classList.toggle("is-running", running && active.action === card.dataset.stepAction);
    });

    const st = job ? job.status : "ready";
    const labels = {
      ready: T.jobs_ready,
      running: T.jobs_running,
      completed: T.jobs_completed,
      failed: T.jobs_failed,
      cancelled: T.jobs_cancelled
    };
    const actTitle = job ? ((T.action_labels && T.action_labels[job.action]) || job.action) : "";
    let elapsedStr = "";
    if (running && job && job.started_at) {
      const secs = Math.max(0, Math.floor((Date.now() - Date.parse(job.started_at)) / 1000));
      const mm = String(Math.floor(secs / 60)).padStart(2, "0");
      const ss = String(secs % 60).padStart(2, "0");
      elapsedStr = ` · ${mm}:${ss}`;
    }
    statusPill.className = "status-badge" + (job ? " " + st : "");
    statusPill.textContent = job ? `${actTitle} · ${labels[st] || st}${elapsedStr}` : T.jobs_ready;

    logMeta.textContent = job ? `${actTitle}${job.exit_code !== null && job.exit_code !== undefined ? " · çıkış " + job.exit_code : ""}` : "";
    const lines = job && Array.isArray(job.logs) ? job.logs : [];
    logBox.textContent = lines.length ? lines.join("\n") : T.jobs_log_empty;
    logBox.scrollTop = logBox.scrollHeight;

    const justFinished = wasRunning && !running;
    if (justFinished) {
      refreshOpsStats();
    }
    wasRunning = running;

    if (running) {
      if (!pollTimer) pollTimer = window.setInterval(refreshJobs, 1500);
    } else if (pollTimer) {
      window.clearInterval(pollTimer);
      pollTimer = null;
    }

    const alreadyReloadedId = sessionStorage.getItem("gphotos_reloaded_plan_job");
    if (
      justFinished
      && job
      && job.action === "plan"
      && job.status === "completed"
      && job.job_id !== lastCompletedId
      && job.job_id !== alreadyReloadedId
    ) {
      lastCompletedId = job.job_id;
      sessionStorage.setItem("gphotos_reloaded_plan_job", job.job_id);
      showToast(T.jobs_plan_reloading);
      window.setTimeout(() => window.location.reload(), 900);
    } else if (!running && job && job.job_id) {
      lastCompletedId = job.job_id;
    }
  };

  document.getElementById("jobs-copy-log").onclick = async () => {
    try {
      await navigator.clipboard.writeText(logBox.textContent || "");
      showToast(T.jobs_copied_toast);
    } catch (_) {
      // ignore clipboard denial
    }
  };

  async function refreshJobs() {
    try {
      const resp = await fetch("/api/jobs");
      const data = await resp.json();
      if (resp.ok && data.ok) renderJobSnap(data);
    } catch (_) {
      // ignore transient errors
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
      if (!resp.ok || !data.ok) throw new Error(data.error || ("HTTP " + resp.status));
      showToast(T.jobs_started_toast + action);
      renderJobSnap({ active_job: data.job, last_job: data.job });
    } catch (err) {
      showToast(err && err.message ? err.message : String(err));
      refreshJobs();
    }
  }

  tabAlbumsBtn.onclick = () => showView("albums");
  jobsBtn.onclick = () => showView("jobs");
  cancelBtn.onclick = async () => {
    try { await fetch("/api/jobs/cancel", { method: "POST" }); refreshJobs(); }
    catch (err) { showToast(String(err)); }
  };

  document.getElementById("job-run-scan").onclick = () => startJob("scan", {
    limit: Number(document.getElementById("job-scan-limit").value),
    resume: Boolean(document.getElementById("job-scan-resume").checked)
  });
  document.getElementById("job-run-analyze").onclick = () => startJob("analyze", {});
  document.getElementById("job-run-plan").onclick = () => startJob("plan", {
    embedding_provider: document.getElementById("job-plan-provider").value,
    only_cached_embeddings: Boolean(document.getElementById("job-plan-cached").checked)
  });
  document.getElementById("job-run-execute").onclick = () => startJob("execute", {
    confirmed: Boolean(confirmCb.checked)
  });
  document.getElementById("job-run-login").onclick = () => startJob("init-login", {});
  document.getElementById("job-run-sync").onclick = () => startJob("sync-albums", {});
  document.getElementById("job-run-audit").onclick = () => startJob("audit-albums", {});
  document.getElementById("job-run-doctor").onclick = () => startJob("doctor", {});
  document.getElementById("job-run-estimate").onclick = () => startJob("estimate", {});
  document.getElementById("job-run-backfill").onclick = () => startJob("backfill-metadata", {});
  document.getElementById("job-run-geo").onclick = () => startJob("geo-enrich", {});
  document.getElementById("job-run-cleanup").onclick = () => startJob("cleanup", {});

  // If no plan exists yet, open directly on the Operations view
  if (ITEMS.length === 0) {
    showView("jobs");
  }
}

renderAll();
