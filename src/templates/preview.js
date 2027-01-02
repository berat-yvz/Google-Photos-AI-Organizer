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
    account_connect_short: "Google'a Bağlan",
    account_connecting_short: "Bağlanıyor...",
    account_connected_short: "Google Bağlı",
    account_modal_title: "Google Hesabı",
    account_modal_sub: "Otomasyon bayrağı olmadan temiz Chrome penceresiyle bağlanın; giriş otomatik algılanır.",
    account_status_connected: "Bağlı",
    account_status_disconnected: "Bağlı Değil",
    account_status_profile_only: "Doğrulama Gerekli",
    account_status_connecting: "Chrome Bekleniyor...",
    account_not_connected: "Henüz Google hesabı bağlanmadı",
    account_connected_fallback: "Doğrulanmış Google Hesabı",
    account_connect_btn: "Google Hesabına Bağlan",
    account_reconnect_btn: "Hesabı Yeniden Bağla / Değiştir",
    account_verify_btn: "Bağlantıyı Doğrula",
    account_reset_btn: "Oturumu Sıfırla",
    account_advanced_summary: "Gelişmiş: Açık Chrome'a Bağlan (CDP)",
    account_cdp_btn: "Bağlan",
    account_privacy_note: "Yalnızca yerel tarayıcı profili kullanılır; Google şifreniz saklanmaz ve hiçbir fotoğraf silinmez.",
    account_meta_verified: "Son doğrulama: {time}",
    account_meta_profile_ready: "Yerel tarayıcı profili mevcut (doğrulamak için tıklayın).",
    account_meta_no_profile: "İlk bağlantıda temiz Chrome penceresi açılır; giriş yaptığınızda otomatik algılanır.",
    account_reset_confirm: "Eski profil ve oturum çerezleri yerel yedekte saklanacak. Yeni profille devam edilsin mi?",
    account_reset_done: "Tarayıcı oturumu sıfırlandı. Yeniden bağlanabilirsiniz.",
    account_live_waiting: "Chrome penceresinde Google hesabınıza giriş yapın; giriş tamamlandığında otomatik algılanacak...",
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
    stat_pending_burst_fmt: "{unique} tekil · {burst} seri kopya",
    stat_analyzed: "Planlanabilir",
    stat_analyzed_sub: "Adım 3 için hazır",
    stat_planned: "Uygulama Bekleyen",
    stat_planned_sub: "Adım 4 için hazır",
    stat_organized: "Düzenlenen",
    stat_organized_sub: "Albümlere yerleştirildi",
    stat_albums_fmt: "{active} / {owned} hedef albüm",
    stat_albums_shared_fmt: "{active} / {owned} hedef (+{shared} paylaşılan)",
    stat_albums_tooltip_fmt: "{created} araç · {existing} mevcut · {frozen} dondurulmuş · {shared} paylaşılan",
    stat_skipped_fmt: "{in_album} albümde · {video} video",
    albums_modal_title: "Albüm Durumu & Yönetimi",
    albums_modal_sub: "Hedef, dondurulmuş ve paylaşılan albümleri görüntüleyin; dondurulmuş albümleri tek tıkla planlamaya açın veya kapatın.",
    albums_filter_all: "Tümü",
    albums_filter_frozen: "Dondurulmuş",
    albums_filter_eligible: "Hedef",
    albums_filter_tool: "Araçla Oluşturulan",
    albums_filter_shared: "Paylaşılan",
    albums_search_ph: "Albüm ara...",
    albums_empty: "Bu filtreyle eşleşen albüm bulunamadı.",
    albums_btn_unfreeze: "Hedefe Aç",
    albums_btn_freeze: "Dondur",
    albums_badge_eligible: "Hedef",
    albums_badge_frozen: "Dondurulmuş",
    albums_badge_shared: "Paylaşılan",
    albums_updated_toast: "Albüm durumu güncellendi",
    auto_progress_fmt: "Adım {done}/{total} · Aktif: {active}",
    auto_summary_fmt: "Sabah Özeti: {ok}/{total} adım tamamlandı · Süre: {dur}",
    auto_summary_fail_suffix: " · {fail} hata",
    action_labels: {
      autopilot: "Otomatik Gece Modu",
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
    account_connect_short: "Connect Google",
    account_connecting_short: "Connecting...",
    account_connected_short: "Google Connected",
    account_modal_title: "Google Account",
    account_modal_sub: "Connect via a clean desktop Chrome window without automation flags; sign-in is detected automatically.",
    account_status_connected: "Connected",
    account_status_disconnected: "Not Connected",
    account_status_profile_only: "Needs Verification",
    account_status_connecting: "Waiting for Chrome...",
    account_not_connected: "No Google account connected yet",
    account_connected_fallback: "Verified Google Account",
    account_connect_btn: "Connect Google Account",
    account_reconnect_btn: "Reconnect / Switch Account",
    account_verify_btn: "Verify Connection",
    account_reset_btn: "Reset Session",
    account_advanced_summary: "Advanced: Attach to Running Chrome (CDP)",
    account_cdp_btn: "Connect",
    account_privacy_note: "Uses only a local browser profile; your Google password is never stored and no photos are deleted.",
    account_meta_verified: "Last verified: {time}",
    account_meta_profile_ready: "Local browser profile found (click Verify to check session).",
    account_meta_no_profile: "A clean Chrome window will open; sign-in is detected automatically with no terminal needed.",
    account_reset_confirm: "Keep the old profile and cookies in a local backup and start with a new profile?",
    account_reset_done: "Browser session reset. You can sign in again.",
    account_live_waiting: "Sign in to Google in the opened Chrome window; connection will be detected automatically...",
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
    stat_pending_burst_fmt: "{unique} unique · {burst} burst dup",
    stat_analyzed: "Ready to Plan",
    stat_analyzed_sub: "Ready for Step 3",
    stat_planned: "Ready to Apply",
    stat_planned_sub: "Ready for Step 4",
    stat_organized: "Organized",
    stat_organized_sub: "Placed in albums",
    stat_albums_fmt: "{active} / {owned} target albums",
    stat_albums_shared_fmt: "{active} / {owned} target (+{shared} shared)",
    stat_albums_tooltip_fmt: "{created} tool · {existing} existing · {frozen} frozen · {shared} shared",
    stat_skipped_fmt: "{in_album} in albums · {video} videos",
    albums_modal_title: "Album Status & Management",
    albums_modal_sub: "Inspect target, frozen, and shared albums; toggle frozen albums open or closed for AI planning.",
    albums_filter_all: "All",
    albums_filter_frozen: "Frozen",
    albums_filter_eligible: "Target",
    albums_filter_tool: "Created by Tool",
    albums_filter_shared: "Shared",
    albums_search_ph: "Search albums...",
    albums_empty: "No albums match this filter.",
    albums_btn_unfreeze: "Allow as Target",
    albums_btn_freeze: "Freeze",
    albums_badge_eligible: "Target",
    albums_badge_frozen: "Frozen",
    albums_badge_shared: "Shared",
    albums_updated_toast: "Album status updated",
    auto_progress_fmt: "Step {done}/{total} · Active: {active}",
    auto_summary_fmt: "Morning Summary: {ok}/{total} steps completed · Duration: {dur}",
    auto_summary_fail_suffix: " · {fail} failed",
    action_labels: {
      autopilot: "Overnight Autopilot",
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
let lastSelectedKey = null;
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
  document.getElementById("stat-lbl-planned").textContent = T.stat_planned;
  document.getElementById("stat-sub-planned").textContent = T.stat_planned_sub;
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

function pushUndoSnapshot(affected) {
  const snap = affected.map(it => ({
    item: it,
    priority_review: it.priority_review,
    nearest_alt_album: it.nearest_alt_album,
    review_alternatives: it.review_alternatives,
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
  snap.forEach(({ item, ...state }) => Object.assign(item, state));
  document.getElementById("undo-btn").disabled = undoStack.length === 0;
  saveDraftToStorage();
  if (document.getElementById("lightbox").classList.contains("open")) renderLightboxCurrent();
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
  item.priority_review = false;
  item.review_alternatives = [];
  item.nearest_alt_album = "";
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

let activeTriageStep = "all";
const DRAFT_STORAGE_KEY = "gpao_draft_" + String((PLAN_META && PLAN_META.plan_run_id) || "default");

function saveDraftToStorage() {
  try {
    const deltas = [];
    for (const it of ITEMS) {
      if (it.user_modified || it.included !== it.orig_writable) {
        deltas.push({
          media_key: it.media_key,
          action_type: it.action_type,
          target_album_title: it.target_album_title,
          target_album_key: it.target_album_key,
          included: Boolean(it.included),
          reason: it.reason,
          user_modified: Boolean(it.user_modified)
        });
      }
    }
    if (deltas.length > 0) {
      window.localStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify({ saved_at: Date.now(), deltas }));
    } else {
      window.localStorage.removeItem(DRAFT_STORAGE_KEY);
    }
  } catch (_err) { /* ignore storage quota/privacy restrictions */ }
}

function clearDraftStorage() {
  try { window.localStorage.removeItem(DRAFT_STORAGE_KEY); } catch (_err) {}
}

function checkDraftRecovery() {
  const banner = document.getElementById("draft-recovery-banner");
  if (!banner) return;
  try {
    const raw = window.localStorage.getItem(DRAFT_STORAGE_KEY);
    if (!raw) return;
    const parsed = JSON.parse(raw);
    if (!parsed || !Array.isArray(parsed.deltas) || parsed.deltas.length === 0) return;
    const txt = document.getElementById("draft-recovery-text");
    if (txt) {
      txt.textContent = UI_LANG === "en"
        ? `Unsaved local draft found (${parsed.deltas.length} changes). Restore?`
        : `Kaydedilmemiş yerel taslak bulundu (${parsed.deltas.length} değişiklik). Geri yüklensin mi?`;
    }
    banner.style.display = "flex";
    document.getElementById("draft-restore-btn").onclick = () => {
      const byKey = new Map(ITEMS.map(it => [it.media_key, it]));
      for (const d of parsed.deltas) {
        const it = byKey.get(d.media_key);
        if (!it) continue;
        if (it.target_album_title !== d.target_album_title) {
          it.priority_review = false;
          it.nearest_alt_album = "";
          it.review_alternatives = [];
        }
        it.action_type = d.action_type;
        it.target_album_title = d.target_album_title;
        it.target_album_key = d.target_album_key;
        it.included = Boolean(d.included);
        it.reason = d.reason;
        it.user_modified = Boolean(d.user_modified);
      }
      hasUnsavedChanges = true;
      const saveBtn = document.getElementById("save-server-btn");
      if (saveBtn) saveBtn.disabled = false;
      banner.style.display = "none";
      renderAll();
    };
    document.getElementById("draft-discard-btn").onclick = () => {
      clearDraftStorage();
      banner.style.display = "none";
    };
  } catch (_err) { /* ignore malformed draft */ }
}

let activePopoverItem = null;
function closeSharedAlbumPopover() {
  const pop = document.getElementById("shared-album-popover");
  if (pop) pop.style.display = "none";
  activePopoverItem = null;
}

function openSharedAlbumPopover(anchorEl, item) {
  const pop = document.getElementById("shared-album-popover");
  if (!pop) return;
  activePopoverItem = item;

  const top3Wrap = document.getElementById("sap-top3-wrap");
  const baseCands = (item.candidate_albums || []).filter(c => c.source !== "fusion" || c === fusionChoice(item)).slice(0, 3);
  const cands = item.review_alternatives?.length ? item.review_alternatives.slice() : baseCands.slice();
  if (item.nearest_alt_album && !cands.some(c => (c.title || "").toLowerCase() === item.nearest_alt_album.toLowerCase())) {
    cands.unshift({ title: item.nearest_alt_album, score: null });
    if (cands.length > 3) cands.length = 3;
  }
  top3Wrap.textContent = "";
  if (cands.length > 0) {
    top3Wrap.style.display = "flex";
    for (const c of cands) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "sap-top3-chip";
      const pct = typeof c.score === "number" ? ` (${Math.round(c.score * 100)}%)` : "";
      chip.textContent = c.gain !== undefined
        ? c.title + " · Δ +" + c.gain.toFixed(3) : c.title + pct;
      chip.onclick = () => {
        pushUndoSnapshot([item]);
        assignItemToAlbum(item, c.title);
        saveDraftToStorage();
        closeSharedAlbumPopover();
        showToast(fmt(T.moved_card_toast, { title: c.title }));
        renderAll();
      };
      top3Wrap.appendChild(chip);
    }
  } else {
    top3Wrap.style.display = "none";
  }

  const searchEl = document.getElementById("sap-search");
  const listEl = document.getElementById("sap-list");
  const renderList = (qText) => {
    listEl.textContent = "";
    const fq = (qText || "").trim().toLowerCase();
    for (const alb of AVAILABLE_ALBUMS) {
      if (fq && !alb.title.toLowerCase().includes(fq)) continue;
      const opt = document.createElement("button");
      opt.type = "button";
      opt.className = "sap-option";
      opt.role = "option";
      opt.textContent = alb.title;
      opt.onclick = () => {
        pushUndoSnapshot([item]);
        assignItemToAlbum(item, alb.title);
        saveDraftToStorage();
        closeSharedAlbumPopover();
        showToast(fmt(T.moved_card_toast, { title: alb.title }));
        renderAll();
      };
      listEl.appendChild(opt);
    }
  };
  searchEl.value = "";
  searchEl.oninput = (e) => renderList(e.target.value);
  renderList("");

  document.getElementById("sap-new-btn").onclick = () => {
    const created = promptNewAlbumTitle("");
    if (!created) return;
    pushUndoSnapshot([item]);
    assignItemToAlbum(item, created);
    saveDraftToStorage();
    closeSharedAlbumPopover();
    showToast(fmt(T.moved_card_toast, { title: created }));
    renderAll();
  };

  pop.style.display = "flex";
  const rect = anchorEl.getBoundingClientRect();
  const top = Math.min(window.innerHeight - 370, Math.max(12, rect.bottom + 6));
  const left = Math.min(window.innerWidth - 292, Math.max(12, rect.left));
  pop.style.top = `${top}px`;
  pop.style.left = `${left}px`;
  searchEl.focus();
}

function fusionChoice(it) {
  if (it.action_type !== "unassigned_review" || it.reason?.startsWith("fusion_reject:")) return null;
  return it.candidate_albums?.find(c => c.source === "fusion" && c.album_key && c.evidence);
}

function renderFusion(it, box, choice) {
  const panel = document.createElement("section");
  panel.className = "fusion-panel";
  const node = (tag, text) => {
    const el = document.createElement(tag);
    el.textContent = text;
    panel.append(el);
    return el;
  };
  const ev = choice.evidence;
  node("small", english ? "Suggested album" : "Albüm önerisi");
  node("strong", choice.title);
  const votes = Number(choice.stability);
  const neighbors = Number(ev.neighbors);
  node("p", english
    ? `Both models chose this album. ${neighbors} nearby shots support it. The same album led in ${votes} of 20 trials.`
    : `İki model de bu albümü seçti. Yakın zamanda çekilen ${neighbors} kare eşleşmeyi destekliyor. 20 denemenin ${votes} tanesinde aynı albüm öne çıktı.`);
  for (const [name, val] of [["DINO", ev.dino], ["CLIP", ev.clip]]) {
    const row = node("label", name);
    const meter = document.createElement("meter");
    meter.value = Math.min(1, Math.max(0, Number(val)));
    row.append(meter, Number(val).toFixed(2));
  }
  node("small", english ? "Visual similarity · not a probability" : "Görsel benzerlik · olasılık göstermez");
  node("p", (ev.scene > 0
    ? (english ? "The scene also matches." : "Sahne de eşleşiyor.")
    : (english ? "Scene uncertain. Stricter checks passed." : "Sahne belirsiz. Ek kontroller geçti."))
    + (english ? " Lead over runner-up " : " İkinci albümle fark ") + Number(ev.margin).toFixed(2));
  const decide = accept => {
    const album = findAlbumMeta(choice.title);
    if (accept && (!album || album.kind !== "existing" || album.album_media_key !== choice.album_key)) {
      showToast(english ? "Refresh the album list." : "Albüm listesini yenileyin.");
      return;
    }
    pushUndoSnapshot([it]);
    if (accept) assignItemToAlbum(it, choice.title);
    else {
      it.reason = "fusion_reject:" + choice.album_key;
      it.user_modified = true;
    }
    saveDraftToStorage();
    document.getElementById("lb-close").click();
    renderAll();
    showToast(english ? "Save the plan to remember this choice." : "Tercihi hatırlamak için planı kaydet.");
  };
  const yes = node("button", english ? "Add to plan" : "Plana ekle");
  yes.type = "button";
  yes.className = "btn btn-primary btn-sm";
  yes.onclick = () => decide(true);
  const no = node("button", english ? "Dismiss this match" : "Bu eşleşmeyi önerme");
  no.type = "button";
  no.className = "btn btn-soft btn-sm";
  no.onclick = () => decide(false);
  box.append(panel);
}

function getFilteredItems() {
  const q = searchQuery.trim().toLowerCase();
  return ITEMS.filter((it) => {
    if (smartKeys && !smartKeys.has(it.media_key)) return false;
    if (activeTriageStep === "fusion" && !fusionChoice(it)) return false;
    if (activeTriageStep === "priority_review" && !it.priority_review) return false;
    if (activeTriageStep === "step1_new" && it.action_type !== "create_and_add") return false;
    if (activeTriageStep === "step2_review") {
      const lowSim = it.similarity_score !== null && it.similarity_score !== undefined && Number(it.similarity_score) < 0.85;
      const lowConf = it.confidence !== null && it.confidence !== undefined && Number(it.confidence) < 0.70;
      if (it.action_type !== "unassigned_review" && !lowSim && !lowConf) return false;
    }
    if (activeTriageStep === "step3_summary" && !it.user_modified && !isWritableType(it.action_type)) return false;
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
  let priorityCount = 0;
  const counts = { all: ITEMS.length, add_to_existing: 0, create_and_add: 0, noise_album: 0, unassigned_review: 0, skip: 0 };
  for (const it of ITEMS) {
    if (counts[it.action_type] !== undefined) counts[it.action_type]++;
    if (isWritableType(it.action_type) && it.included) writable++;
    if (it.priority_review) priorityCount++;
  }
  const summaryEl = document.getElementById("summary-inline");
  summaryEl.textContent = ITEMS.length > 0
    ? fmt(T.summary_inline, { writable, total: ITEMS.length })
    : T.summary_empty;

  const prioBtn = document.getElementById("triage-priority-btn");
  if (prioBtn) {
    const basePrio = english ? "Priority Review" : "Öncelikli İnceleme";
    prioBtn.textContent = priorityCount > 0 ? `${basePrio} (${priorityCount})` : basePrio;
    prioBtn.classList.toggle("is-empty", priorityCount === 0);
  }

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
      pushUndoSnapshot(ITEMS.filter(it => selectedKeys.has(it.media_key)));
      let moved = 0;
      for (const it of ITEMS) {
        if (selectedKeys.has(it.media_key)) {
          assignItemToAlbum(it, targetTitle);
          moved++;
        }
      }
      selectedKeys.clear();
      lastSelectedKey = null;
      showToast(fmt(T.multi_moved_toast, { count: moved, title: targetTitle }));
      renderAll();
    }, "album-select-inline")
  );
}

let coverMode = true;
let smartKeys = null;
const smartOpen = document.getElementById("smart-open");
const smartFile = document.getElementById("smart-file");
const smartLabel = UI_LANG === "en" ? "Open smart album" : "Akıllı albüm aç";
smartOpen.textContent = smartLabel;
smartOpen.onclick = () => {
  if (!smartKeys) return smartFile.click();
  smartKeys = null;
  smartOpen.textContent = smartLabel;
  selectedGroupKey = null;
  renderAll();
};
smartFile.onchange = async () => {
  const file = smartFile.files[0];
  if (!file) return;
  try {
    if (file.size > 2000000) throw new Error();
    const {media_keys: keys, album_title: title} = JSON.parse(await file.text());
    if (!Array.isArray(keys) || keys.length > 5000 || !keys.every(k => typeof k === "string") ||
        typeof title !== "string" || title.length > 64) throw new Error();
    smartKeys = new Set(keys);
    smartOpen.textContent = "×  " + title;
    selectedGroupKey = null;
    renderAll();
  } catch {
    showToast(UI_LANG === "en" ? "Choose a smart-albums result file." : "smart-albums sonuç dosyasını seçin.");
  } finally { smartFile.value = ""; }
};
const folio = document.getElementById("folio-heading");
const switchView = document.getElementById("folio-switch");
const english = UI_LANG === "en";
switchView.onclick = () => {
  coverMode = Boolean(selectedGroupKey) || !coverMode;
  selectedGroupKey = null;
  renderAll();
};
function previewUnavailable(item) {
  if (!item.is_video) return T.no_preview;
  return english ? "Video · No local preview" : "Video · Yerel önizleme yok";
}
// Keep only the most recently requested JPEG block on the JS heap.
let imageBlockId = -1;
let imageBlock = [];
function previewSource(src) {
  if (!Array.isArray(src)) return src;
  if (imageBlockId !== src[0]) {
    imageBlock = document.getElementById("jpeg-" + src[0]).textContent.split("\n");
    imageBlockId = src[0];
  }
  return imageBlock[src[1]];
}
const pendingImages = new WeakMap();
const lazyImgObserver = typeof IntersectionObserver !== "undefined"
  ? new IntersectionObserver((entries, obs) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const img = entry.target;
        const pendingSrc = pendingImages.get(img);
        if (pendingSrc) {
          img.src = previewSource(pendingSrc);
          pendingImages.delete(img);
        }
        obs.unobserve(img);
      }
    }, { rootMargin: "250px 0px" })
  : null;

function assignLazyImage(img, src, eager) {
  img.decoding = "async";
  if (eager || !lazyImgObserver) {
    img.loading = eager ? "eager" : "lazy";
    if (eager) img.fetchPriority = "high";
    img.src = previewSource(src);
  } else {
    img.loading = "lazy";
    pendingImages.set(img, src);
    lazyImgObserver.observe(img);
  }
}

function releaseContainerImages(container) {
  if (!container) return;
  const imgs = container.querySelectorAll("img");
  for (const img of imgs) {
    if (lazyImgObserver) lazyImgObserver.unobserve(img);
    img.removeAttribute("src");
    pendingImages.delete(img);
  }
}

function renderCovers(container, groups) {
  container.classList.add("cover-wall");
  let coverIdx = 0;
  for (const group of groups) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "folio";
    const print = document.createElement("span");
    print.className = "folio-print";
    const photos = group.items.filter(it => it.img_src && it.included);
    const pool = photos.length ? photos : group.items.filter(it => it.img_src);
    // Sample the whole sequence, avoiding three adjacent frames from the same burst.
    const count = Math.min(3, pool.length);
    print.dataset.frames = count;
    const eagerCover = coverIdx < 8;
    for (let i = 0; i < count; i++) {
      const img = new Image();
      img.alt = "";
      assignLazyImage(img, pool[Math.floor(i * pool.length / count)].img_src, eagerCover);
      print.append(img);
    }
    coverIdx++;
    if (!count) {
      const missing = document.createElement("span");
      missing.className = "missing-cover";
      missing.textContent = group.items.every(it => it.is_video)
        ? previewUnavailable(group.items[0]) : T.no_preview;
      print.append(missing);
    }
    const caption = document.createElement("strong");
    caption.textContent = group.title;
    const info = document.createElement("span");
    info.className = "folio-info";
    info.textContent = group.items.length + " " + T.item_unit + "   ·   " + (T.type_labels[group.action_type] || group.action_type);
    const videos = group.items.filter(it => it.is_video).length;
    if (videos) info.textContent += " · " + videos + (english && videos !== 1 ? " videos" : " video");
    button.append(print, caption, info);
    button.onclick = () => {
      selectedGroupKey = group.key;
      renderAll();
      switchView.focus({preventScroll:true});
      folio.scrollIntoView({block:"start"});
    };
    container.append(button);
  }
}

let sheetPage = 0;
let sheetContext = "";
const albumPages = new Map();
const GROUPS_PER_PAGE = 8;
const CARD_WINDOW = 5 * PAGE_SIZE;

function pageControls(page, pages, change) {
  const bar = document.createElement("nav");
  bar.className = "load-more-bar sheet-pages";
  bar.setAttribute("aria-label", english ? "Pages" : "Sayfalar");
  function button(label, target) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-soft btn-sm";
    btn.disabled = target < 0 || target >= pages;
    btn.textContent = label;
    btn.onclick = () => change(target);
    return btn;
  }
  const status = document.createElement("span");
  status.textContent = (page + 1) + " / " + pages;
  bar.append(button(english ? "← Previous" : "← Önceki", page - 1), status,
    button(english ? "Next →" : "Sonraki →", page + 1));
  return bar;
}

function renderAll() {
  const fusionCount = ITEMS.reduce((n, it) => n + Number(Boolean(fusionChoice(it))), 0);
  const filter = document.getElementById("fusion-filter");
  filter.hidden = !fusionCount && activeTriageStep !== "fusion";
  filter.textContent = (UI_LANG === "en" ? "Suggestions" : "Albüm önerileri") + " · " + fusionCount;
  const context = JSON.stringify([activeTriageStep, activeFilter, activeArchetype, searchQuery,
    sortMode, onlyModified, onlyExcluded, onlyLowSim, onlyJudgeApproved, selectedGroupKey, coverMode]);
  if (sheetContext !== context) {
    sheetContext = context;
    sheetPage = 0;
    albumPages.clear();
  }
  updateSummaryAndCounts();
  updateMultiSelectBar();
  const container = document.getElementById("main-container");
  releaseContainerImages(container);
  container.textContent = "";
  container.classList.remove("cover-wall");
  folio.hidden = true;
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

  const wall = coverMode && !selectedGroupKey;
  folio.hidden = false;
  document.getElementById("folio-index").textContent = visibleGroups.length + (english ? " groups" : " grup") +
    "   /   " + visibleGroups.reduce((n,g) => n + g.items.length, 0).toLocaleString(UI_LANG) + " " + T.item_unit;
  document.getElementById("folio-title").textContent = selectedGroupKey ? visibleGroups[0].title :
    (wall ? (english ? "Album proofs" : "Albüm seçkisi") : (english ? "Contact sheet" : "Fotoğraf dizini"));
  const missing = visibleGroups.reduce((total, g) => total + g.items.filter(it => !it.img_src).length, 0);
  if (missing) document.getElementById("folio-index").textContent +=
    "  /  " + missing + (english ? " without preview" : " önizlemesiz");
  switchView.textContent = wall ? (english ? "Show photos" : "Fotoğrafları göster") :
    (english ? "← Album covers" : "← Albüm kapakları");
  if (wall) {
    renderCovers(container, visibleGroups);
    return;
  }

  const pageCount = Math.ceil(visibleGroups.length / GROUPS_PER_PAGE);
  sheetPage = Math.min(sheetPage, pageCount - 1);
  const begin = sheetPage * GROUPS_PER_PAGE;
  const changePage = page => {
    sheetPage = page;
    renderAll();
    container.querySelector(".sheet-pages button:not(:disabled)")?.focus({preventScroll:true});
    folio.scrollIntoView({block:"start"});
  };
  if (pageCount > 1) container.append(pageControls(sheetPage, pageCount, changePage));
  for (const grp of visibleGroups.slice(begin, begin + GROUPS_PER_PAGE)) {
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
        const oldLower = grp.title.toLowerCase();
        const targetItems = ITEMS.filter(x => x.action_type === "create_and_add" && (x.target_album_title || "") === grp.title);
        pushUndoSnapshot(targetItems);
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
        pushUndoSnapshot(grp.items);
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
        pushUndoSnapshot(grp.items);
        for (const it of grp.items) it.included = true;
        renderAll();
      };
      const btnNone = document.createElement("button");
      btnNone.type = "button";
      btnNone.className = "btn btn-ghost btn-sm";
      btnNone.textContent = T.clear_all;
      btnNone.onclick = () => {
        pushUndoSnapshot(grp.items);
        for (const it of grp.items) it.included = false;
        renderAll();
      };
      actions.append(btnAll, btnNone);
    }

    head.append(left, actions);
    sec.appendChild(head);

    if (!isCollapsed) {
      const limit = groupVisibleLimits.get(grp.key) || PAGE_SIZE;
      const orderedItems = activeTriageStep === "priority_review"
        ? grp.items.slice().sort((a, b) => (a.silhouette_score ?? 0) - (b.silhouette_score ?? 0))
        : grp.items;
      const paged = limit >= CARD_WINDOW && orderedItems.length > CARD_WINDOW;
      const pages = Math.ceil(orderedItems.length / CARD_WINDOW);
      const page = paged ? Math.min(albumPages.get(grp.key) || 0, pages - 1) : 0;
      const offset = page * CARD_WINDOW;
      const shown = orderedItems.slice(offset, offset + Math.min(limit, CARD_WINDOW));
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
          assignLazyImage(img, it.img_src, globalPos < 12);
          img.alt = cleanCaption(it) || it.media_key;
          frame.appendChild(img);
        } else {
          const ph = document.createElement("div");
          ph.className = "photo-placeholder";
          ph.textContent = previewUnavailable(it);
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
          const lastSelectedIdx = renderedCardOrder.indexOf(lastSelectedKey);
          if (e.shiftKey && lastSelectedIdx >= 0) {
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
          lastSelectedKey = it.media_key;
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
            pushUndoSnapshot([it]);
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
        } else if (it.priority_review) {
          const pr = document.createElement("span");
          pr.className = "card-priority-badge";
          const silTxt = typeof it.silhouette_score === "number" ? it.silhouette_score.toFixed(2) : "";
          pr.textContent = english ? `Priority ${silTxt}` : `Öncelik ${silTxt}`;
          if (it.nearest_alt_album) {
            pr.title = english
              ? `Closer album: ${it.nearest_alt_album}`
              : `Daha yakın albüm: ${it.nearest_alt_album}`;
          }
          frame.appendChild(pr);
        }

        frame.onclick = () => openLightbox(it, orderedItems, offset + itemPos);

        const foot = document.createElement("div");
        foot.className = "card-foot";
        const cap = document.createElement("span");
        cap.className = "card-caption";
        const proposed = fusionChoice(it);
        cap.textContent = proposed ? "↗ " + proposed.title : cleanCaption(it);
        if (proposed) cap.classList.add("fusion-caption");
        const moveBtn = document.createElement("button");
        moveBtn.type = "button";
        moveBtn.className = "card-move-trigger";
        moveBtn.textContent = it.target_album_title ? `↗ ${it.target_album_title}` : `${T.move_card_placeholder} ▾`;
        moveBtn.onclick = (e) => {
          e.stopPropagation();
          openSharedAlbumPopover(moveBtn, it);
        };
        foot.append(cap, moveBtn);

        card.append(frame, foot);
        grid.appendChild(card);
      });

      sec.appendChild(grid);

      if (paged) {
        const position = Array.from(container.children).length;
        sec.append(pageControls(page, pages, target => {
          albumPages.set(grp.key, target);
          renderAll();
          const current = container.children[position];
          current?.querySelector(".sheet-pages button:not(:disabled)")?.focus({preventScroll:true});
          current?.scrollIntoView({block:"start"});
        }));
      } else if (grp.items.length > shown.length) {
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
        btnAllItems.textContent = grp.items.length > CARD_WINDOW
          ? (english ? "Browse pages" : "Sayfalara göz at")
          : fmt(T.show_all, { total: grp.items.length });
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
  if (pageCount > 1) container.append(pageControls(sheetPage, pageCount, changePage));
}

function getSafeExternalUrl(raw) {
  if (typeof raw !== "string") return "#";
  const trimmed = raw.trim();
  if (/^https?:\/\//i.test(trimmed)) return trimmed;
  return "#";
}

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? (meta.getAttribute("content") || "") : "";
}

function buildPostHeaders() {
  const headers = { "Content-Type": "application/json" };
  const token = getCsrfToken();
  if (token) headers["X-CSRF-Token"] = token;
  return headers;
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
  const image = document.getElementById("lb-img");
  const unavailable = document.getElementById("lb-unavailable");
  image.hidden = !it.img_src;
  unavailable.hidden = Boolean(it.img_src);
  unavailable.textContent = previewUnavailable(it);
  image.alt = cleanCaption(it) || T.no_preview;
  if (it.img_src) image.src = previewSource(it.img_src);
  else image.removeAttribute("src");
  document.getElementById("lb-counter").textContent = `${lbIndex + 1} / ${lbGroupItems.length}`;
  document.getElementById("lb-prev").disabled = lbIndex <= 0;
  document.getElementById("lb-next").disabled = lbIndex >= lbGroupItems.length - 1;
  const stPrev = document.getElementById("lb-stage-prev");
  const stNext = document.getElementById("lb-stage-next");
  if (stPrev) stPrev.disabled = lbIndex <= 0;
  if (stNext) stNext.disabled = lbIndex >= lbGroupItems.length - 1;
  document.getElementById("lb-link").hidden = !it.url && !it.google_photos_url;
  document.getElementById("lb-link").href = getSafeExternalUrl(it.url || it.google_photos_url || "");

  const actBox = document.getElementById("lb-quick-actions");
  actBox.textContent = "";
  const suggestion = fusionChoice(it);
  if (suggestion) renderFusion(it, actBox, suggestion);
  if (it.priority_review && it.review_alternatives?.length) {
    const hint = document.createElement("small");
    hint.textContent = english ? "Suggested moves · gain in cosine similarity" : "Taşıma önerileri · kosinüs benzerliği artışı";
    actBox.append(hint);
    for (const choice of it.review_alternatives) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-soft review-move";
      btn.textContent = "→ " + choice.title + "  (+" + choice.gain.toFixed(3) + ")";
      btn.onclick = () => {
        pushUndoSnapshot([it]);
        assignItemToAlbum(it, choice.title);
        saveDraftToStorage();
        renderAll();
        renderLightboxCurrent();
      };
      actBox.append(btn);
    }
  }
  const moveSel = buildAlbumSelect(
    it.target_album_title || "",
    T.move_card_placeholder,
    (targetTitle) => {
      pushUndoSnapshot([it]);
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
      pushUndoSnapshot([it]);
      it.included = !it.included;
      showToast(it.included ? T.included_toast : T.excluded_toast);
      renderAll();
      renderLightboxCurrent();
    };
    actBox.appendChild(toggleBtn);
  }

  const metaBox = document.getElementById("lb-meta");
  metaBox.textContent = "";
  const simLabel = (it.similarity_score !== null && it.similarity_score !== undefined)
    ? `${Math.round(Number(it.similarity_score) * 100)}%`
    : "-";
  const rows = [
    [T.lb_album, it.target_album_title || T.unassigned_group_title],
    [UI_LANG === "en" ? "Reason" : "Gerekçe", it.reason?.startsWith("fusion_reject:") ? (english ? "Dismissed" : "Reddedildi") : it.reason || "-"],
    [UI_LANG === "en" ? "Match Score" : "Eşleşme Skoru", simLabel],
    [T.lb_summary, cleanCaption(it) || "-"],
    [T.lb_location, it.location_name || "-"],
    [T.lb_file, it.file_name || "-"]
  ];
  for (const [label, val] of (suggestion ? rows.slice(3) : rows)) {
    const row = document.createElement("div");
    row.className = "lb-meta-item";
    const strong = document.createElement("strong");
    strong.textContent = label;
    const span = document.createElement("span");
    span.textContent = val;
    row.append(strong, span);
    metaBox.appendChild(row);
  }
  const bd = it.score_breakdown && typeof it.score_breakdown === "object" ? Object.entries(it.score_breakdown) : [];
  if (bd.length > 0 && !suggestion) {
    const bdWrap = document.createElement("div");
    bdWrap.className = "lb-meta-item";
    const titleEl = document.createElement("strong");
    titleEl.textContent = UI_LANG === "en" ? "Score Breakdown" : "Skor Katkıları";
    const barList = document.createElement("div");
    barList.className = "xai-bar-list";
    for (const [k, v] of bd) {
      const num = Number(v);
      if (Number.isNaN(num)) continue;
      const pct = Math.max(0, Math.min(100, Math.round(num * 100)));
      const bRow = document.createElement("div");
      bRow.className = "xai-bar-row";
      const lbl = document.createElement("span");
      lbl.textContent = k;
      const track = document.createElement("div");
      track.className = "xai-bar-track";
      const fill = document.createElement("div");
      fill.className = "xai-bar-fill";
      fill.style.width = `${pct}%`;
      track.appendChild(fill);
      const valSpan = document.createElement("span");
      valSpan.textContent = `${pct}%`;
      bRow.append(lbl, track, valSpan);
      barList.appendChild(bRow);
    }
    bdWrap.append(titleEl, barList);
    metaBox.appendChild(bdWrap);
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
  pushUndoSnapshot(ITEMS.filter(it => selectedKeys.has(it.media_key)));
  for (const it of ITEMS) if (selectedKeys.has(it.media_key) && isWritableType(it.action_type)) it.included = true;
  selectedKeys.clear();
  renderAll();
};
document.getElementById("multi-exclude-btn").onclick = () => {
  pushUndoSnapshot(ITEMS.filter(it => selectedKeys.has(it.media_key)));
  for (const it of ITEMS) if (selectedKeys.has(it.media_key) && isWritableType(it.action_type)) it.included = false;
  selectedKeys.clear();
  renderAll();
};
document.getElementById("multi-clear-btn").onclick = () => {
  selectedKeys.clear();
  lastSelectedKey = null;
  renderAll();
};

// Header & toolbar bindings
if (window.matchMedia("(max-width: 960px)").matches) document.getElementById("album-sidebar").classList.add("hidden");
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
  if (coverMode) { coverMode = false; renderAll(); }
};
document.getElementById("toggle-modified").onclick = (e) => { onlyModified = !onlyModified; e.currentTarget.classList.toggle("active", onlyModified); renderAll(); };
document.getElementById("toggle-excluded").onclick = (e) => { onlyExcluded = !onlyExcluded; e.currentTarget.classList.toggle("active", onlyExcluded); renderAll(); };
document.getElementById("toggle-low-sim").onclick = (e) => { onlyLowSim = !onlyLowSim; e.currentTarget.classList.toggle("active", onlyLowSim); renderAll(); };
document.getElementById("toggle-judge").onclick = (e) => { onlyJudgeApproved = !onlyJudgeApproved; e.currentTarget.classList.toggle("active", onlyJudgeApproved); renderAll(); };

document.getElementById("collapse-all-btn").onclick = () => {
  coverMode = false;
  selectedGroupKey = null;
  for (const g of buildAllGroups(getFilteredItems())) collapsedGroups.add(g.key);
  renderAll();
};
document.getElementById("expand-all-btn").onclick = () => {
  coverMode = false;
  collapsedGroups.clear();
  renderAll();
};
document.getElementById("reset-filters-btn").onclick = () => {
  smartKeys = null;
  smartOpen.textContent = smartLabel;
  activeTriageStep = "all";
  document.querySelectorAll("[data-triage]").forEach(b => b.classList.toggle("active", b.dataset.triage === "all"));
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
    closeSharedAlbumPopover();
    const accModalEl = document.getElementById("account-modal");
    if (accModalEl && accModalEl.classList.contains("open")) { document.getElementById("account-modal-close").click(); return; }
    if (scModal.classList.contains("open")) { scModal.classList.remove("open"); return; }
    if (lbEl.classList.contains("open")) { lbEl.classList.remove("open"); return; }
    if (selectedKeys.size > 0) { selectedKeys.clear(); lastSelectedKey = null; renderAll(); return; }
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
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); undoLastAction(); saveDraftToStorage(); return; }
  if (!lbEl.classList.contains("open")) return;
  const kLow = e.key.toLowerCase();
  if (e.key === "ArrowLeft" && lbIndex > 0) { e.preventDefault(); lbIndex--; renderLightboxCurrent(); }
  else if (e.key === "ArrowRight" && lbIndex < lbGroupItems.length - 1) { e.preventDefault(); lbIndex++; renderLightboxCurrent(); }
  else if (kLow === "a" || kLow === "x") {
    const it = lbGroupItems[lbIndex];
    if (it && isWritableType(it.action_type)) {
      e.preventDefault();
      pushUndoSnapshot([it]);
      it.included = kLow === "a";
      saveDraftToStorage();
      showToast(it.included ? T.included_toast : T.excluded_toast);
      if (lbIndex < lbGroupItems.length - 1) lbIndex++;
      renderAll();
      renderLightboxCurrent();
    }
  } else if (kLow === "m") {
    e.preventDefault();
    const sel = document.querySelector("#lb-quick-actions select");
    if (sel) sel.focus();
  } else if (e.key === " ") {
    const it = lbGroupItems[lbIndex];
    if (it && isWritableType(it.action_type)) {
      e.preventDefault();
      pushUndoSnapshot([it]);
      it.included = !it.included;
      saveDraftToStorage();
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
        archetype: it.archetype || null,
        score_breakdown: it.score_breakdown || {},
        candidate_albums: Array.isArray(it.candidate_albums) ? it.candidate_albums : []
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
      archetype: it.archetype || null,
      score_breakdown: it.score_breakdown || {},
      candidate_albums: Array.isArray(it.candidate_albums) ? it.candidate_albums : []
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
        headers: buildPostHeaders(),
        body: JSON.stringify(buildExportDoc())
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || ("HTTP " + resp.status));
      hasUnsavedChanges = false;
      clearDraftStorage();
      for (const it of ITEMS) {
        if (it.reason?.startsWith("fusion_reject:") || isWritableType(it.action_type)) {
          it.candidate_albums = (it.candidate_albums || []).filter(c => c.source !== "fusion");
          if (it.reason?.startsWith("fusion_reject:")) it.reason = null;
        }
      }
      const fbCnt = Number(data.decision_count ?? data.feedback_count ?? 0);
      if (fbCnt > 0) {
        const fbMsg = UI_LANG === "en"
          ? `Saved · ${fbCnt} user preferences learned for future plans.`
          : `Kaydedildi · ${fbCnt} kullanıcı tercihi öğrenildi ve sonraki planlara yansıtılacak.`;
        showToast(fbMsg);
      } else {
        showToast(T.saved_server_toast);
      }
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
    "job-run-autopilot",
    "job-run-scan", "job-run-analyze", "job-run-plan", "job-fusion", "job-run-execute",
    "job-run-login", "job-run-sync", "job-run-audit", "job-run-doctor", "job-run-estimate",
    "job-run-backfill", "job-run-geo", "job-run-cleanup"
  ].map(id => document.getElementById(id));
  const autoTrackEl = document.getElementById("autopilot-steps-track");
  const autoSumBar = document.getElementById("autopilot-summary-bar");
  const autoSumText = document.getElementById("autopilot-summary-text");
  const autoSumPct = document.getElementById("autopilot-summary-pct");
  const autoProgFill = document.getElementById("autopilot-progress-fill");
  const autoCardEl = document.getElementById("autopilot-card");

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

  function applyRecommendedStep(totalPhotos, pendingCount, analyzedCount, plannedCount = 0) {
    let rec = "scan";
    if (totalPhotos === 0) rec = "scan";
    else if (pendingCount > 0) rec = "analyze";
    else if (analyzedCount > 0 && ITEMS.length === 0) rec = "plan";
    else if (ITEMS.some(it => isWritableType(it.action_type) && it.included)) rec = "execute";
    else if (analyzedCount > 0) rec = "plan";
    else if (plannedCount > 0) rec = "execute";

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
      if (data.account) renderAccountState(data.account);
      const st = data.stats || {};
      const by = st.photos_by_status || {};
      const total = Number(st.total_photos ?? 0);
      const pending = Number(by.pending ?? 0);
      const analyzed = Number(by.analyzed ?? 0);
      const planned = Number(by.planned ?? 0);
      const organized = Number(by.organized ?? 0);
      const skippedInAlbum = Number(by.skipped_in_album ?? 0);
      const skippedVideo = Number(by.skipped_video ?? 0);
      const burstDups = Number(st.pending_burst_duplicates ?? 0);
      const activeAlbums = Number(st.eligible_owned_albums ?? 0);
      const ownedAlbums = Number(st.owned_albums ?? 0);
      const sharedAlbums = Number(st.shared_albums ?? 0);
      const frozenAlbums = Number(st.frozen_owned_albums ?? Math.max(0, ownedAlbums - activeAlbums));
      const createdAlbums = Number(st.created_eligible_albums ?? 0);
      const existingAlbums = Number(st.existing_eligible_albums ?? Math.max(0, activeAlbums - createdAlbums));

      document.getElementById("stat-val-total").textContent = total.toLocaleString(UI_LANG);
      const albumsEl = document.getElementById("stat-sub-albums");
      albumsEl.textContent = fmt(
        sharedAlbums > 0 ? T.stat_albums_shared_fmt : T.stat_albums_fmt,
        {
          active: activeAlbums.toLocaleString(UI_LANG),
          owned: ownedAlbums.toLocaleString(UI_LANG),
          shared: sharedAlbums.toLocaleString(UI_LANG)
        }
      );
      albumsEl.title = fmt(T.stat_albums_tooltip_fmt, {
        created: createdAlbums.toLocaleString(UI_LANG),
        existing: existingAlbums.toLocaleString(UI_LANG),
        frozen: frozenAlbums.toLocaleString(UI_LANG),
        shared: sharedAlbums.toLocaleString(UI_LANG)
      });
      const skippedEl = document.getElementById("stat-sub-skipped");
      if (skippedEl) {
        skippedEl.textContent = (skippedInAlbum > 0 || skippedVideo > 0)
          ? fmt(T.stat_skipped_fmt, {
              in_album: skippedInAlbum.toLocaleString(UI_LANG),
              video: skippedVideo.toLocaleString(UI_LANG)
            })
          : "";
      }
      document.getElementById("stat-val-pending").textContent = pending.toLocaleString(UI_LANG);
      document.getElementById("stat-sub-pending").textContent = burstDups > 0
        ? fmt(T.stat_pending_burst_fmt, {
            unique: Math.max(0, pending - burstDups).toLocaleString(UI_LANG),
            burst: burstDups.toLocaleString(UI_LANG)
          })
        : T.stat_pending_sub;
      document.getElementById("stat-val-analyzed").textContent = analyzed.toLocaleString(UI_LANG);
      document.getElementById("stat-val-planned").textContent = planned.toLocaleString(UI_LANG);
      document.getElementById("stat-val-organized").textContent = organized.toLocaleString(UI_LANG);
      applyRecommendedStep(total, pending, analyzed, planned);
    } catch (_) {
      // ignore transient errors
    }
  }

  // Album Status & Management Modal
  const albumsModal = document.getElementById("albums-modal");
  const albumsCloseBtn = document.getElementById("albums-modal-close");
  const albumsListEl = document.getElementById("albums-list");
  const albumsSearchEl = document.getElementById("albums-search");
  const albumsPills = Array.from(document.querySelectorAll("[data-album-filter]"));
  let albumsCache = [];
  let albumsFilter = "all";
  let albumsLoadError = "";

  document.getElementById("albums-modal-title").textContent = T.albums_modal_title;
  document.getElementById("albums-modal-sub").textContent = T.albums_modal_sub;
  albumsSearchEl.placeholder = T.albums_search_ph;
  const pillTextMap = {
    all: T.albums_filter_all,
    frozen: T.albums_filter_frozen,
    eligible: T.albums_filter_eligible,
    tool: T.albums_filter_tool,
    shared: T.albums_filter_shared
  };

  function renderAlbumsModalList() {
    const q = (albumsSearchEl.value || "").trim().toLowerCase();
    const counts = {
      all: albumsCache.length,
      frozen: albumsCache.filter(a => !a.is_shared && !a.is_thematic_eligible).length,
      eligible: albumsCache.filter(a => !a.is_shared && a.is_thematic_eligible).length,
      tool: albumsCache.filter(a => !a.is_shared && a.source === "created_by_tool").length,
      shared: albumsCache.filter(a => a.is_shared).length
    };
    for (const pill of albumsPills) {
      const k = pill.dataset.albumFilter;
      pill.textContent = `${pillTextMap[k] || k} (${counts[k] ?? 0})`;
      pill.classList.toggle("active", k === albumsFilter);
    }
    if (albumsLoadError) {
      albumsListEl.textContent = albumsLoadError;
      return;
    }
    const filtered = albumsCache.filter(a => {
      if (albumsFilter === "frozen" && (a.is_shared || a.is_thematic_eligible)) return false;
      if (albumsFilter === "eligible" && (a.is_shared || !a.is_thematic_eligible)) return false;
      if (albumsFilter === "tool" && (a.is_shared || a.source !== "created_by_tool")) return false;
      if (albumsFilter === "shared" && !a.is_shared) return false;
      if (q && !a.title.toLowerCase().includes(q) && !(a.reason || "").toLowerCase().includes(q)) return false;
      return true;
    });
    if (!filtered.length) {
      albumsListEl.textContent = T.albums_empty;
      return;
    }
    albumsListEl.innerHTML = "";
    for (const alb of filtered) {
      const row = document.createElement("div");
      row.className = "album-row";
      const titleEl = document.createElement("span");
      titleEl.className = "album-row-title";
      titleEl.textContent = alb.title;
      titleEl.title = alb.title;

      const countEl = document.createElement("span");
      countEl.className = "album-row-count";
      countEl.textContent = `${Number(alb.item_count || 0).toLocaleString(UI_LANG)} öğe`;

      const badge = document.createElement("span");
      badge.className = "album-badge " + (
        alb.is_shared ? "is-shared" : (alb.is_thematic_eligible ? "is-eligible" : "is-frozen")
      );
      badge.textContent = alb.is_shared
        ? T.albums_badge_shared
        : (alb.is_thematic_eligible ? T.albums_badge_eligible : T.albums_badge_frozen);

      const reasonEl = document.createElement("span");
      reasonEl.className = "album-row-reason";
      reasonEl.textContent = alb.reason || "";
      reasonEl.title = alb.reason || "";

      const actionWrap = document.createElement("span");
      if (!alb.is_shared) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-soft btn-sm";
        btn.textContent = alb.is_thematic_eligible ? T.albums_btn_freeze : T.albums_btn_unfreeze;
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            const resp = await fetch("/api/albums/eligibility", {
              method: "POST",
              headers: buildPostHeaders(),
              body: JSON.stringify({
                album_media_key: alb.album_media_key,
                eligible: !alb.is_thematic_eligible
              })
            });
            const data = await resp.json();
            if (!resp.ok || !data.ok) throw new Error(data.error || "Hata");
            showToast(T.albums_updated_toast);
            await loadAlbumsOverview();
            refreshOpsStats();
          } catch (err) {
            showToast(String(err.message || err));
            btn.disabled = false;
          }
        };
        actionWrap.appendChild(btn);
      }

      row.append(titleEl, countEl, badge, reasonEl, actionWrap);
      albumsListEl.appendChild(row);
    }
  }

  async function loadAlbumsOverview() {
    albumsLoadError = "";
    try {
      const resp = await fetch("/api/albums-overview");
      const ct = resp.headers.get("content-type") || "";
      if (!ct.includes("application/json")) {
        throw new Error(`API yanıtı JSON değil (HTTP ${resp.status}). Sunucuyu (main.py ui) yeniden başlatın.`);
      }
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || "Hata");
      albumsCache = Array.isArray(data.albums) ? data.albums : [];
      renderAlbumsModalList();
    } catch (err) {
      albumsCache = [];
      albumsLoadError = String(err.message || err);
      renderAlbumsModalList();
    }
  }

  const openAlbumsBtn = document.getElementById("stat-sub-albums");
  if (openAlbumsBtn && albumsModal) {
    openAlbumsBtn.addEventListener("click", () => {
      albumsModal.classList.add("open");
      loadAlbumsOverview();
    });
    albumsCloseBtn.addEventListener("click", () => albumsModal.classList.remove("open"));
    albumsModal.addEventListener("click", (e) => {
      if (e.target === albumsModal) albumsModal.classList.remove("open");
    });
    for (const pill of albumsPills) {
      pill.addEventListener("click", () => {
        albumsFilter = pill.dataset.albumFilter || "all";
        renderAlbumsModalList();
      });
    }
    albumsSearchEl.addEventListener("input", renderAlbumsModalList);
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
    if (autoCardEl) {
      autoCardEl.classList.toggle("is-running", running && active.action === "autopilot");
    }
    if (autoTrackEl) {
      const steps = job && Array.isArray(job.steps) ? job.steps : [];
      if (steps.length > 0) {
        const iconMap = {
          pending: "○",
          running: "◉",
          completed: "✓",
          failed: "⚠",
          timed_out: "⏱",
          cancelled: "■"
        };
        autoTrackEl.textContent = "";
        steps.forEach((s) => {
          const pill = document.createElement("span");
          pill.className = "auto-step-pill " + (s.status || "pending");
          const lbl = (T.action_labels && T.action_labels[s.action]) || s.action;
          const dur = s.duration_sec !== null && s.duration_sec !== undefined ? ` (${s.duration_sec}s)` : "";
          const note = s.note ? ` · ${s.note}` : "";
          pill.textContent = `${iconMap[s.status] || "○"} ${s.index}. ${lbl}${dur}${note}`;
          autoTrackEl.appendChild(pill);
        });
        autoTrackEl.style.display = "flex";
      } else {
        autoTrackEl.style.display = "none";
      }
      if (autoSumBar && autoSumText && autoSumPct && autoProgFill) {
        if (steps.length > 0 && job && job.action === "autopilot") {
          const finishedCount = steps.filter(s => s.status && s.status !== "pending" && s.status !== "running").length;
          const activeStep = steps.find(s => s.status === "running");
          const pct = running
            ? Math.min(99, Math.round(((finishedCount + (activeStep ? 0.35 : 0)) / steps.length) * 100))
            : 100;
          autoProgFill.style.width = `${pct}%`;
          if (running) {
            const actLbl = activeStep ? ((T.action_labels && T.action_labels[activeStep.action]) || activeStep.action) : "—";
            autoSumText.textContent = fmt(T.auto_progress_fmt, {
              done: finishedCount,
              total: steps.length,
              active: actLbl
            });
            autoSumPct.textContent = `${pct}%`;
          } else {
            const sm = job.summary || {};
            const okSteps = sm.completed_steps ?? steps.filter(s => s.status === "completed").length;
            const failSteps = (sm.failed_steps ?? 0) + (sm.timed_out_steps ?? 0);
            const durSec = Number(sm.duration_sec ?? 0);
            const durStr = durSec >= 60 ? `${Math.round(durSec / 60)} dk` : `${durSec} sn`;
            let msg = fmt(T.auto_summary_fmt, { ok: okSteps, total: steps.length, dur: durStr });
            if (failSteps > 0) msg += fmt(T.auto_summary_fail_suffix, { fail: failSteps });
            const d = sm.delta || null;
            if (d) {
              const parts = [];
              if (d.new_photos) parts.push(`${d.new_photos > 0 ? "+" : ""}${d.new_photos} fotoğraf`);
              if (d.planned_delta) parts.push(`${d.planned_delta > 0 ? "+" : ""}${d.planned_delta} planlanan`);
              if (d.organized_delta) parts.push(`${d.organized_delta > 0 ? "+" : ""}${d.organized_delta} düzenlenen`);
              if (d.new_albums) parts.push(`${d.new_albums > 0 ? "+" : ""}${d.new_albums} albüm`);
              if (parts.length) msg += ` · ${parts.join(", ")}`;
            }
            autoSumText.textContent = msg;
            autoSumPct.textContent = `${okSteps}/${steps.length}`;
          }
          autoSumBar.style.display = "flex";
        } else {
          autoSumBar.style.display = "none";
        }
      }
    }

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
      refreshAccountStatus();
    }
    wasRunning = running;
    updateAccountModalFromJob(job, running);

    if (running) {
      if (!pollTimer) pollTimer = window.setInterval(refreshJobs, 1500);
    } else if (pollTimer) {
      window.clearInterval(pollTimer);
      pollTimer = null;
    }

    const alreadyReloadedId = sessionStorage.getItem("gphotos_reloaded_plan_job");
    const planSucceededInJob = Boolean(
      job
      && (
        (job.action === "plan" && job.status === "completed")
        || (
          job.action === "autopilot"
          && Array.isArray(job.steps)
          && job.steps.some((s) => s.action === "plan" && s.status === "completed")
        )
      )
    );
    if (
      justFinished
      && planSucceededInJob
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
      const opts = Object.assign({}, options || {});
      const needsExecToken = (action === "execute" && opts.confirmed)
        || (action === "autopilot" && opts.include_execute && opts.confirmed);
      if (needsExecToken) {
        const tokResp = await fetch("/api/execute-token", {
          method: "POST",
          headers: buildPostHeaders(),
          body: JSON.stringify({ action, plan_run_id: PLAN_META.plan_run_id || "" })
        });
        const tokData = await tokResp.json();
        if (!tokResp.ok || !tokData.ok || !tokData.execute_token) {
          throw new Error(tokData.error || ("HTTP " + tokResp.status));
        }
        opts.execute_token = tokData.execute_token;
      }
      const resp = await fetch("/api/jobs/run", {
        method: "POST",
        headers: buildPostHeaders(),
        body: JSON.stringify({ action, options: opts })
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
    try {
      await fetch("/api/jobs/cancel", {
        method: "POST",
        headers: buildPostHeaders(),
        body: "{}"
      });
      refreshJobs();
    } catch (err) { showToast(String(err)); }
  };

  const autoBtn = document.getElementById("job-run-autopilot");
  if (autoBtn) {
    autoBtn.onclick = () => {
      const includeExec = Boolean(document.getElementById("job-auto-include-execute").checked);
      startJob("autopilot", {
        scan_limit: Number(document.getElementById("job-auto-scan-limit").value),
        max_cycles: Number(document.getElementById("job-auto-cycles").value),
        step_timeout_minutes: Number(document.getElementById("job-auto-timeout").value),
        embedding_provider: document.getElementById("job-plan-provider").value,
        only_cached_embeddings: Boolean(document.getElementById("job-plan-cached").checked),
        include_execute: includeExec,
        confirmed: includeExec
      });
    };
  }
  document.getElementById("job-run-scan").onclick = () => startJob("scan", {
    limit: Number(document.getElementById("job-scan-limit").value),
    resume: Boolean(document.getElementById("job-scan-resume").checked)
  });
  document.getElementById("job-run-analyze").onclick = () => startJob("analyze", {});
  const refresh = document.getElementById("job-fusion");
  refresh.hidden = !PLAN_META.fusion_available;
  refresh.textContent = english ? "Refresh suggestions" : "Önerileri yenile";
  refresh.onclick = () => {
    if (hasUnsavedChanges) return showToast(english ? "Save your edits first." : "Önce değişiklikleri kaydet.");
    startJob("plan", { fusion: true });
  };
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

  // Google Account Profile Pill & Connection Modal
  const accountBtn = document.getElementById("account-btn");
  const accountDot = document.getElementById("account-dot");
  const accountBtnLabel = document.getElementById("account-btn-label");
  const accountModal = document.getElementById("account-modal");
  const accountCloseBtn = document.getElementById("account-modal-close");
  const accountIdentityEl = document.getElementById("account-identity");
  const accountStatusBadge = document.getElementById("account-status-badge");
  const accountMetaEl = document.getElementById("account-meta");
  const accountLiveBox = document.getElementById("account-live-box");
  const accountConnectBtn = document.getElementById("account-connect-btn");
  const accountVerifyBtn = document.getElementById("account-verify-btn");
  const accountResetBtn = document.getElementById("account-reset-btn");
  const accountCdpInput = document.getElementById("account-cdp-url");
  const accountCdpBtn = document.getElementById("account-cdp-btn");
  let lastAccountState = null;

  if (accountBtn && accountModal) {
    accountBtn.style.display = "inline-flex";
    document.getElementById("account-modal-title").textContent = T.account_modal_title;
    document.getElementById("account-modal-sub").textContent = T.account_modal_sub;
    document.getElementById("account-verify-btn").textContent = T.account_verify_btn;
    document.getElementById("account-reset-btn").textContent = T.account_reset_btn;
    document.getElementById("account-advanced-summary").textContent = T.account_advanced_summary;
    document.getElementById("account-cdp-btn").textContent = T.account_cdp_btn;
    document.getElementById("account-privacy-note").textContent = T.account_privacy_note;
  }

  function renderAccountState(acc, isLoginRunning = false) {
    if (acc) lastAccountState = acc;
    const state = acc || lastAccountState || { connected: false, status: "disconnected" };
    if (!accountBtn) return;

    const connected = Boolean(state.connected);
    accountBtn.classList.toggle("connected", connected && !isLoginRunning);
    accountBtn.classList.toggle("connecting", isLoginRunning);
    if (accountDot) {
      accountDot.className = "account-dot " + (isLoginRunning ? "connecting" : (connected ? "connected" : "disconnected"));
    }
    if (accountBtnLabel) {
      if (isLoginRunning) {
        accountBtnLabel.textContent = T.account_connecting_short;
      } else if (connected) {
        accountBtnLabel.textContent = state.account_masked || T.account_connected_short;
      } else {
        accountBtnLabel.textContent = state.profile_exists || state.status === "unknown" ? T.account_status_profile_only : T.account_connect_short;
      }
    }
    if (accountIdentityEl) {
      accountIdentityEl.textContent = connected
        ? (state.account_masked || T.account_connected_fallback)
        : state.status === "unknown" ? (english ? "Verification inconclusive" : "Doğrulama sonuçlanmadı")
          : state.profile_exists ? (english ? "Local Chrome profile" : "Yerel Chrome profili") : T.account_not_connected;
    }
    if (accountStatusBadge) {
      if (isLoginRunning) {
        accountStatusBadge.className = "status-badge running";
        accountStatusBadge.textContent = T.account_status_connecting;
      } else if (connected) {
        accountStatusBadge.className = "status-badge completed";
        accountStatusBadge.textContent = T.account_status_connected;
      } else if (state.profile_exists || state.status === "unknown") {
        accountStatusBadge.className = "status-badge";
        accountStatusBadge.textContent = T.account_status_profile_only;
      } else {
        accountStatusBadge.className = "status-badge";
        accountStatusBadge.textContent = T.account_status_disconnected;
      }
    }
    if (accountMetaEl) {
      if (state.verified_at) {
        accountMetaEl.textContent = fmt(T.account_meta_verified, { time: state.verified_at.replace("T", " ").replace("Z", " UTC") });
      } else if (state.profile_exists) {
        accountMetaEl.textContent = T.account_meta_profile_ready;
      } else {
        accountMetaEl.textContent = T.account_meta_no_profile;
      }
    }
    if (accountConnectBtn) {
      accountConnectBtn.textContent = connected ? T.account_reconnect_btn : T.account_connect_btn;
      accountConnectBtn.disabled = isLoginRunning;
    }
    if (accountVerifyBtn) accountVerifyBtn.disabled = isLoginRunning;
    if (accountResetBtn) {
      accountResetBtn.disabled = isLoginRunning || !state.can_reset;
      if (!state.can_reset && state.profile_exists && accountMetaEl) {
        accountMetaEl.textContent += english ? " · Reset unavailable for unmanaged profiles." : " · Yönetilmeyen profil sıfırlanamaz.";
      }
    }
    if (accountCdpBtn) accountCdpBtn.disabled = isLoginRunning;
  }

  function updateAccountModalFromJob(job, running) {
    const isLoginJob = Boolean(job && job.action === "init-login");
    renderAccountState(lastAccountState, Boolean(running && isLoginJob));
    if (!accountLiveBox) return;
    if (!isLoginJob) {
      if (!running) accountLiveBox.style.display = "none";
      return;
    }
    const lines = Array.isArray(job.logs) ? job.logs.filter(Boolean) : [];
    const tail = lines.slice(-3).join("\n");
    accountLiveBox.style.display = "block";
    accountLiveBox.textContent = tail || (running ? T.account_live_waiting : "");
  }

  async function refreshAccountStatus() {
    try {
      const resp = await fetch("/api/account");
      const data = await resp.json();
      if (resp.ok && data.ok && data.account) {
        renderAccountState(data.account);
      }
    } catch (_) {
      // ignore transient errors
    }
  }

  if (accountBtn && accountModal) {
    accountBtn.onclick = () => {
      accountModal.classList.add("open");
      accountCloseBtn.focus();
      refreshAccountStatus();
    };
    accountCloseBtn.onclick = () => { accountModal.classList.remove("open"); accountBtn.focus(); };
    accountModal.onclick = (e) => { if (e.target === accountModal) accountCloseBtn.click(); };
    accountConnectBtn.onclick = () => startJob("init-login", {});
    accountVerifyBtn.onclick = () => startJob("init-login", { check_only: true });
    accountCdpBtn.onclick = () => {
      const urlVal = (accountCdpInput && accountCdpInput.value || "").trim();
      startJob("init-login", urlVal ? { cdp_url: urlVal } : {});
    };
    accountResetBtn.onclick = async () => {
      if (!window.confirm(T.account_reset_confirm)) return;
      try {
        const resp = await fetch("/api/account/reset", {
          method: "POST",
          headers: buildPostHeaders(),
          body: JSON.stringify({ confirm: true })
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) throw new Error(data.error || ("HTTP " + resp.status));
        if (data.account) renderAccountState(data.account);
        if (accountLiveBox) accountLiveBox.style.display = "none";
        showToast(T.account_reset_done);
      } catch (err) {
        showToast(err && err.message ? err.message : String(err));
      }
    };
    refreshAccountStatus();
  }

  // If no plan exists yet, open directly on the Operations view
  if (ITEMS.length === 0) {
    showView("jobs");
  }
}

const triageBar = document.getElementById("guided-triage-bar");
if (triageBar) {
  const labelsByKey = english
    ? { all: "All", priority_review: "Priority Review", step1_new: "01  New albums", step2_review: "02  Check matches", step3_summary: "03  Final selection" }
    : { all: "Tümü", priority_review: "Öncelikli İnceleme", step1_new: "01  Yeni albümler", step2_review: "02  Eşleşmeleri incele", step3_summary: "03  Son seçim" };
  document.getElementById("triage-bar-label").textContent = english ? "Review" : "İnceleme";
  triageBar.querySelectorAll("[data-triage]").forEach((el) => {
    const k = el.dataset.triage || "";
    if (labelsByKey[k]) el.textContent = labelsByKey[k];
  });
  triageBar.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-triage]");
    if (!btn) return;
    activeTriageStep = btn.dataset.triage || "all";
    coverMode = activeTriageStep === "all" || activeTriageStep === "step1_new";
    selectedGroupKey = null;
    triageBar.querySelectorAll("button[data-triage]").forEach(b => b.classList.toggle("active", b === btn));
    renderAll();
  });
}

const pendingPill = document.getElementById("pending-micro-pill");
if (pendingPill && Array.isArray(PENDING_MICRO_CLUSTERS) && PENDING_MICRO_CLUSTERS.length > 0) {
  const topP = PENDING_MICRO_CLUSTERS[0];
  pendingPill.textContent = UI_LANG === "en"
    ? `Accumulating: ${PENDING_MICRO_CLUSTERS.length} (${topP.suggested_title || topP.primary_domain} ${topP.member_count}/${topP.target_min_size})`
    : `Biriken Anılar: ${PENDING_MICRO_CLUSTERS.length} (${topP.suggested_title || topP.primary_domain} ${topP.member_count}/${topP.target_min_size})`;
  pendingPill.style.display = "inline-flex";
}

document.addEventListener("click", (e) => {
  const pop = document.getElementById("shared-album-popover");
  if (pop && pop.style.display !== "none" && !e.target.closest("#shared-album-popover") && !e.target.closest(".card-move-trigger")) {
    closeSharedAlbumPopover();
  }
});

// Similar Album Rebalancer (Serve Mode)
(function initRebalancerUI() {
  const openBtn = document.getElementById("rebalance-btn");
  const modal = document.getElementById("rebalance-modal");
  if (!openBtn || !modal) return;
  if (!SERVE_MODE) return;
  openBtn.style.display = "inline-flex";

  const closeBtn = document.getElementById("rebalance-close");
  const summaryEl = document.getElementById("rebalance-summary");
  const pairsSec = document.getElementById("rebalance-pairs-section");
  const pairsList = document.getElementById("rebalance-pairs-list");
  const movesSec = document.getElementById("rebalance-moves-section");
  const movesList = document.getElementById("rebalance-moves-list");
  const selectAllBtn = document.getElementById("rebalance-select-all");
  const clearAllBtn = document.getElementById("rebalance-clear-all");
  const refreshBtn = document.getElementById("rebalance-refresh-btn");
  const applyBtn = document.getElementById("rebalance-apply-btn");

  let currentMoves = [];

  const syncApplyBtn = () => {
    const checkedCount = movesList.querySelectorAll("input[type='checkbox']:checked").length;
    applyBtn.disabled = checkedCount === 0;
    applyBtn.textContent = checkedCount > 0
      ? `Seçilenleri Plana Uygula (${checkedCount})`
      : "Seçilenleri Plana Uygula";
  };

  async function applyMerge(sourceAlbum, targetAlbum, targetKey, targetActionType) {
    try {
      const resp = await fetch("/api/rebalance-apply", {
        method: "POST",
        headers: buildPostHeaders(),
        body: JSON.stringify({
          moves: [],
          merges: [{
            source_album: sourceAlbum,
            target_album: targetAlbum,
            target_album_key: targetKey || null,
            target_action_type: targetActionType || ""
          }]
        })
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || ("HTTP " + resp.status));
      showToast(`"${sourceAlbum}" → "${targetAlbum}" birleştirildi (${data.merged_photo_count} fotoğraf). Sayfa yenileniyor...`);
      window.setTimeout(() => window.location.reload(), 900);
    } catch (err) {
      showToast(err && err.message ? err.message : String(err));
    }
  }

  function renderReport(data) {
    const pairs = Array.isArray(data.similar_pairs) ? data.similar_pairs : [];
    const moves = Array.isArray(data.reassignments) ? data.reassignments : [];
    currentMoves = moves;

    summaryEl.textContent = `${data.analyzed_albums || 0} albüm ve ${data.analyzed_photos || 0} fotoğraf analiz edildi · ${pairs.length} benzer albüm çifti · ${moves.length} yeniden yerleştirme önerisi bulundu.`;

    pairsList.textContent = "";
    if (pairs.length > 0) {
      pairsSec.style.display = "block";
      pairs.forEach((p) => {
        const card = document.createElement("div");
        card.className = "rebalance-pair-card";

        const top = document.createElement("div");
        top.className = "rebalance-pair-top";
        const titles = document.createElement("span");
        titles.className = "rebalance-pair-titles";
        titles.textContent = `${p.album_a} (${p.album_a_count}) ↔ ${p.album_b} (${p.album_b_count})`;
        const simBadge = document.createElement("span");
        simBadge.className = "status-badge" + (p.merge_recommended ? " running" : "");
        simBadge.textContent = `Benzerlik %${Math.round((p.centroid_sim || 0) * 100)}` + (p.merge_recommended ? " · Birleştirme Önerilir" : "");
        top.appendChild(titles);
        top.appendChild(simBadge);
        card.appendChild(top);

        const meta = document.createElement("div");
        meta.className = "rebalance-pair-meta";
        const metaParts = [];
        if (p.same_domain && p.dominant_domain) metaParts.push(`Ortak kategori: ${p.dominant_domain}`);
        if (Array.isArray(p.shared_tags) && p.shared_tags.length > 0) {
          metaParts.push(`Ortak etiketler: ${p.shared_tags.join(", ")}`);
        }
        meta.textContent = metaParts.join(" · ") || "Yüksek görsel/anlamsal benzerlik";
        card.appendChild(meta);

        const actions = document.createElement("div");
        actions.className = "rebalance-pair-actions";
        const btnBA = document.createElement("button");
        btnBA.type = "button";
        btnBA.className = "btn btn-soft btn-sm";
        btnBA.textContent = `"${p.album_b}" → "${p.album_a}" Birleştir`;
        btnBA.onclick = () => applyMerge(p.album_b, p.album_a, p.album_a_key, p.album_a_action_type);

        const btnAB = document.createElement("button");
        btnAB.type = "button";
        btnAB.className = "btn btn-ghost btn-sm";
        btnAB.textContent = `"${p.album_a}" → "${p.album_b}" Birleştir`;
        btnAB.onclick = () => applyMerge(p.album_a, p.album_b, p.album_b_key, p.album_b_action_type);

        actions.appendChild(btnBA);
        actions.appendChild(btnAB);
        card.appendChild(actions);
        pairsList.appendChild(card);
      });
    } else {
      pairsSec.style.display = "none";
    }

    movesList.textContent = "";
    if (moves.length > 0) {
      movesSec.style.display = "block";
      moves.forEach((mv, idx) => {
        const row = document.createElement("label");
        row.className = "rebalance-move-row";

        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = true;
        cb.dataset.moveIndex = String(idx);
        cb.onchange = syncApplyBtn;
        row.appendChild(cb);

        if (mv.thumb_src) {
          const img = document.createElement("img");
          img.className = "rebalance-move-thumb";
          img.src = mv.thumb_src;
          img.alt = mv.theme || mv.media_key;
          img.loading = "lazy";
          row.appendChild(img);
        }

        const info = document.createElement("div");
        info.className = "rebalance-move-info";
        const route = document.createElement("div");
        route.className = "rebalance-move-route";
        route.textContent = `${mv.from_album} (%${Math.round((mv.self_sim || 0) * 100)}) → ${mv.to_album} (%${Math.round((mv.target_sim || 0) * 100)})`;
        const desc = document.createElement("div");
        desc.className = "rebalance-move-summary";
        desc.textContent = mv.visual_summary || mv.theme || mv.media_key;
        info.appendChild(route);
        info.appendChild(desc);
        row.appendChild(info);

        const delta = document.createElement("span");
        delta.className = "rebalance-move-delta";
        delta.textContent = `+%${Math.round((mv.delta || 0) * 100)}`;
        row.appendChild(delta);

        movesList.appendChild(row);
      });
    } else {
      movesSec.style.display = "none";
    }

    syncApplyBtn();
  }

  async function runAnalyze() {
    summaryEl.textContent = "Benzer albümler ve fotoğraf yerleşimleri analiz ediliyor...";
    pairsSec.style.display = "none";
    movesSec.style.display = "none";
    applyBtn.disabled = true;
    try {
      const resp = await fetch("/api/rebalance-analyze");
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || ("HTTP " + resp.status));
      renderReport(data);
    } catch (err) {
      summaryEl.textContent = "Analiz hatası: " + (err && err.message ? err.message : String(err));
    }
  }

  openBtn.onclick = () => {
    modal.classList.add("open");
    runAnalyze();
  };
  closeBtn.onclick = () => modal.classList.remove("open");
  modal.addEventListener("click", (e) => {
    if (e.target === modal) modal.classList.remove("open");
  });
  refreshBtn.onclick = runAnalyze;
  selectAllBtn.onclick = () => {
    movesList.querySelectorAll("input[type='checkbox']").forEach((c) => { c.checked = true; });
    syncApplyBtn();
  };
  clearAllBtn.onclick = () => {
    movesList.querySelectorAll("input[type='checkbox']").forEach((c) => { c.checked = false; });
    syncApplyBtn();
  };
  applyBtn.onclick = async () => {
    const selected = [];
    movesList.querySelectorAll("input[type='checkbox']:checked").forEach((c) => {
      const mv = currentMoves[Number(c.dataset.moveIndex)];
      if (mv) {
        selected.push({
          media_key: mv.media_key,
          to_album: mv.to_album,
          to_album_key: mv.to_album_key || null,
          to_action_type: mv.to_action_type || ""
        });
      }
    });
    if (!selected.length) return;
    applyBtn.disabled = true;
    try {
      const resp = await fetch("/api/rebalance-apply", {
        method: "POST",
        headers: buildPostHeaders(),
        body: JSON.stringify({ moves: selected, merges: [] })
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || ("HTTP " + resp.status));
      showToast(`${data.moved_count} fotoğraf ilgili albüme taşındı (öğrenme kaydedildi). Sayfa yenileniyor...`);
      window.setTimeout(() => window.location.reload(), 900);
    } catch (err) {
      showToast(err && err.message ? err.message : String(err));
      syncApplyBtn();
    }
  };
})();

checkDraftRecovery();
renderAll();
