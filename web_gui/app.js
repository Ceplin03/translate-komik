// =====================================================================
// AUTO COMIC TRANSLATOR - UNIFIED STUDIO & MONITOR CONTROLLER (Vanilla JS)
// =====================================================================

document.addEventListener('DOMContentLoaded', () => {
  // Global State
  const state = {
    env: {
      gemini_keys: [],
      model_name: 'gemini-3-flash-preview',
      target_lang: 'Indonesian',
      translation_provider: 'auto',
      deepl_api_key: '',
    },
    candidateModels: [],
    scanData: null,
    isScanning: false,
    activeMode: 'file', // 'file', 'all', 'upload', 'url'
    inputFiles: [],
    outputFiles: [],
    sorterPanels: [],
    pollTimer: null,
    lastLogCount: 0,
  };

  // -------------------------------------------------------------
  // DOM ELEMENTS
  // -------------------------------------------------------------
  // Top Tabs
  const tabBtnStudio = document.getElementById('tab-btn-studio');
  const tabBtnSorter = document.getElementById('tab-btn-sorter');
  const tabBtnMonitor = document.getElementById('tab-btn-monitor');
  const viewStudio = document.getElementById('view-studio');
  const viewSorter = document.getElementById('view-sorter');
  const viewMonitor = document.getElementById('view-monitor');
  const systemStatusPill = document.getElementById('system-status-pill');
  const systemStatusText = document.getElementById('system-status-text');
  const btnOpenOutputFolder = document.getElementById('btn-open-output-folder');
  const btnQuickRead = document.getElementById('btn-quick-read');

  // Sorter Elements
  const btnSorterViewWebtoon = document.getElementById('btn-sorter-view-webtoon');
  const btnSorterDownloadZip = document.getElementById('btn-sorter-download-zip');
  const btnSorterReverse = document.getElementById('btn-sorter-reverse');
  const btnSorterClear = document.getElementById('btn-sorter-clear');
  const sorterDropzone = document.getElementById('sorter-dropzone');
  const sorterFileInput = document.getElementById('sorter-file-input');
  const sorterChapterSelect = document.getElementById('sorter-chapter-select');
  const btnSorterLoadChapter = document.getElementById('btn-sorter-load-chapter');
  const sorterCountLabel = document.getElementById('sorter-count-label');
  const sorterPanelsGrid = document.getElementById('sorter-panels-grid');
  const sorterEmptyState = document.getElementById('sorter-empty-state');

  // Studio Elements
  const modePills = document.querySelectorAll('.mode-pill');
  const modeContainers = {
    file: document.getElementById('mode-container-file'),
    all: document.getElementById('mode-container-all'),
    upload: document.getElementById('mode-container-upload'),
    url: document.getElementById('mode-container-url'),
  };

  const selectInputFile = document.getElementById('select-input-file');
  const btnRefreshInputFiles = document.getElementById('btn-refresh-input-files');
  const inputThumbnailBox = document.getElementById('input-thumbnail-box');
  const inputThumbnailName = document.getElementById('input-thumbnail-name');
  const inputThumbnailSize = document.getElementById('input-thumbnail-size');
  const inputThumbnailImg = document.getElementById('input-thumbnail-img');

  const allFilesSummary = document.getElementById('all-files-summary');
  const dropzone = document.getElementById('dropzone');
  const fileUploadInput = document.getElementById('file-upload-input');
  const uploadStatusBox = document.getElementById('upload-status-box');
  const uploadFilename = document.getElementById('upload-filename');
  const uploadProgressText = document.getElementById('upload-progress-text');
  const inputUrlTarget = document.getElementById('input-url-target');
  const checkCfManual = document.getElementById('check-cf-manual');

  const studioModelSelect = document.getElementById('studio-model-select');
  const studioProviderSelect = document.getElementById('studio-provider-select');
  const checkReStitch = document.getElementById('check-re-stitch');
  const checkCreateCbz = document.getElementById('check-create-cbz');
  const btnStartTranslate = document.getElementById('btn-start-translate');
  const btnCancelTranslate = document.getElementById('btn-cancel-translate');

  // Progress & Stepper
  const studioSubtitleStatus = document.getElementById('studio-subtitle-status');
  const studioTimer = document.getElementById('studio-timer');
  const studioProgressFill = document.getElementById('studio-progress-fill');
  const studioStageLabel = document.getElementById('studio-stage-label');
  const studioPctLabel = document.getElementById('studio-pct-label');
  const consoleLogsContainer = document.getElementById('console-logs-container');
  const btnClearLogs = document.getElementById('btn-clear-logs');

  const stepSlice = document.getElementById('step-slice');
  const stepOcr = document.getElementById('step-ocr');
  const stepClean = document.getElementById('step-clean');
  const stepTypeset = document.getElementById('step-typeset');
  const stepStitch = document.getElementById('step-stitch');

  const outputFilesGrid = document.getElementById('output-files-grid');
  const btnRefreshOutputFiles = document.getElementById('btn-refresh-output-files');

  // Lightbox Modal
  const imageModal = document.getElementById('image-modal');
  const modalTitle = document.getElementById('modal-title');
  const modalImg = document.getElementById('modal-img');
  const modalDownloadBtn = document.getElementById('modal-download-btn');
  const btnCloseModal = document.getElementById('btn-close-modal');

  // Webtoon Fullscreen Reader Elements
  const webtoonReaderOverlay = document.getElementById('webtoon-reader-overlay');
  const btnCloseReader = document.getElementById('btn-close-reader');
  const readerChapterSelect = document.getElementById('reader-chapter-select');
  const readerCurrentIndex = document.getElementById('reader-current-index');
  const readerTotalPanels = document.getElementById('reader-total-panels');
  const readerWidthSelect = document.getElementById('reader-width-select');
  const btnReaderEditOrder = document.getElementById('btn-reader-edit-order');
  const btnReaderDownloadZip = document.getElementById('btn-reader-download-zip');
  const btnReaderTop = document.getElementById('btn-reader-top');
  const btnReaderBottom = document.getElementById('btn-reader-bottom');
  const btnReaderFs = document.getElementById('btn-reader-fs');
  const readerScrollContainer = document.getElementById('reader-scroll-container');
  const readerStrip = document.getElementById('reader-strip');
  const readerEndCard = document.getElementById('reader-end-card');
  const btnEndCardTop = document.getElementById('btn-end-card-top');
  const btnEndCardDownload = document.getElementById('btn-end-card-download');
  const btnEndCardClose = document.getElementById('btn-end-card-close');
  const btnReaderFloatTop = document.getElementById('btn-reader-float-top');
  const btnReaderFloatBottom = document.getElementById('btn-reader-float-bottom');

  // Monitor Elements
  const btnCheckAll = document.getElementById('btn-check-all');
  const btnAutoOptimize = document.getElementById('btn-auto-optimize');
  const iconRefresh = document.getElementById('icon-refresh');
  const metricKeysCount = document.getElementById('metric-keys-count');
  const metricKeysBadge = document.getElementById('metric-keys-badge');
  const metricActiveModel = document.getElementById('metric-active-model');
  const metricDeeplRemaining = document.getElementById('metric-deepl-remaining');
  const metricDeeplBadge = document.getElementById('metric-deepl-badge');
  const metricDeeplProgress = document.getElementById('metric-deepl-progress');
  const metricDeeplSub = document.getElementById('metric-deepl-sub');
  const metricProviderName = document.getElementById('metric-provider-name');

  const geminiKeysList = document.getElementById('gemini-keys-list');
  const modelsMatrixGrid = document.getElementById('models-matrix-grid');
  const matrixTimestamp = document.getElementById('matrix-timestamp');

  const btnOpenAddKey = document.getElementById('btn-open-add-key');
  const addKeyContainer = document.getElementById('add-key-container');
  const inputNewKey = document.getElementById('input-new-key');
  const btnSubmitAddKey = document.getElementById('btn-submit-add-key');
  const btnCancelAddKey = document.getElementById('btn-cancel-add-key');

  const deeplStatusBadge = document.getElementById('deepl-status-badge');
  const deeplUsageNumbers = document.getElementById('deepl-usage-numbers');
  const deeplBarFill = document.getElementById('deepl-bar-fill');
  const deeplPctText = document.getElementById('deepl-pct-text');
  const deeplRemainingText = document.getElementById('deepl-remaining-text');
  const deeplLatencyChip = document.getElementById('deepl-latency-chip');
  const btnTestDeepl = document.getElementById('btn-test-deepl');

  const mymemoryStatusBadge = document.getElementById('mymemory-status-badge');
  const mymemoryLatencyChip = document.getElementById('mymemory-latency-chip');
  const btnTestMymemory = document.getElementById('btn-test-mymemory');

  const sandboxInput = document.getElementById('sandbox-input');
  const sandboxProvider = document.getElementById('sandbox-provider');
  const sandboxModel = document.getElementById('sandbox-model');
  const btnRunSandbox = document.getElementById('btn-run-sandbox');
  const sandboxOutputBox = document.getElementById('sandbox-output-box');
  const sandboxResultProvider = document.getElementById('sandbox-result-provider');
  const sandboxResultLatency = document.getElementById('sandbox-result-latency');
  const sandboxResultText = document.getElementById('sandbox-result-text');

  const envSettingsForm = document.getElementById('env-settings-form');
  const envModelSelect = document.getElementById('env-model-select');
  const envProviderSelect = document.getElementById('env-provider-select');
  const envTargetLang = document.getElementById('env-target-lang');
  const envDeeplKey = document.getElementById('env-deepl-key');

  const toastContainer = document.getElementById('toast-container');

  // -------------------------------------------------------------
  // TOAST NOTIFICATIONS
  // -------------------------------------------------------------
  function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    const icon = type === 'success' ? '✅' : type === 'error' ? '❌' : 'ℹ️';
    toast.innerHTML = `<span>${icon}</span> <span>${message}</span>`;
    toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      toast.style.transition = 'all 0.3s ease';
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  }

  // -------------------------------------------------------------
  // TAB NAVIGATION
  // -------------------------------------------------------------
  function switchTab(tabId) {
    [tabBtnStudio, tabBtnSorter, tabBtnMonitor].forEach((btn) => btn && btn.classList.remove('active'));
    [viewStudio, viewSorter, viewMonitor].forEach((v) => v && v.classList.remove('active'));

    if (tabId === 'studio') {
      tabBtnStudio.classList.add('active');
      viewStudio.classList.add('active');
    } else if (tabId === 'sorter') {
      tabBtnSorter.classList.add('active');
      viewSorter.classList.add('active');
      loadSorterChaptersDropdown();
    } else if (tabId === 'monitor') {
      tabBtnMonitor.classList.add('active');
      viewMonitor.classList.add('active');
      if (!state.scanData) scanAllApis();
    }
  }

  tabBtnStudio.addEventListener('click', () => switchTab('studio'));
  tabBtnSorter.addEventListener('click', () => switchTab('sorter'));
  tabBtnMonitor.addEventListener('click', () => switchTab('monitor'));

  // -------------------------------------------------------------
  // STUDIO INPUT MODES
  // -------------------------------------------------------------
  modePills.forEach((pill) => {
    pill.addEventListener('click', () => {
      modePills.forEach((p) => p.classList.remove('active'));
      pill.classList.add('active');
      const mode = pill.getAttribute('data-mode');
      state.activeMode = mode;

      Object.keys(modeContainers).forEach((k) => {
        if (k === mode) {
          modeContainers[k].classList.remove('hidden');
        } else {
          modeContainers[k].classList.add('hidden');
        }
      });
    });
  });

  // -------------------------------------------------------------
  // LOAD INPUT & OUTPUT FILES
  // -------------------------------------------------------------
  async function loadInputFiles() {
    try {
      const res = await fetch('/api/files/input');
      const files = await res.json();
      state.inputFiles = files;
      selectInputFile.innerHTML = '';

      if (files.length === 0) {
        selectInputFile.innerHTML = '<option value="">(Folder input/ kosong - Upload atau masukkan file)</option>';
        inputThumbnailBox.classList.add('hidden');
        allFilesSummary.textContent = 'Folder input/ kosong.';
        return;
      }

      files.forEach((f) => {
        const opt = document.createElement('option');
        opt.value = f.name;
        opt.textContent = `${f.name} (${f.size_formatted})`;
        selectInputFile.appendChild(opt);
      });

      allFilesSummary.textContent = `Ditemukan ${files.length} file gambar di folder input/`;
      updateSelectedInputThumbnail();
    } catch (err) {
      console.error('Gagal memuat input files:', err);
    }
  }

  function updateSelectedInputThumbnail() {
    const selectedName = selectInputFile.value;
    if (!selectedName) {
      inputThumbnailBox.classList.add('hidden');
      return;
    }

    const fileObj = state.inputFiles.find((f) => f.name === selectedName);
    if (fileObj && fileObj.url) {
      inputThumbnailBox.classList.remove('hidden');
      inputThumbnailName.textContent = fileObj.name;
      inputThumbnailSize.textContent = fileObj.size_formatted;
      inputThumbnailImg.src = fileObj.url;
    } else {
      inputThumbnailBox.classList.add('hidden');
    }
  }

  selectInputFile.addEventListener('change', updateSelectedInputThumbnail);
  btnRefreshInputFiles.addEventListener('click', () => {
    loadInputFiles();
    showToast('Daftar file input diperbarui', 'info');
  });

  async function loadOutputFiles() {
    try {
      const res = await fetch('/api/files/output');
      const files = await res.json();
      state.outputFiles = files;
      renderOutputFiles(files);
    } catch (err) {
      console.error('Gagal memuat output files:', err);
    }
  }

  function renderOutputFiles(files) {
    outputFilesGrid.innerHTML = '';
    if (files.length === 0) {
      outputFilesGrid.innerHTML = '<div class="metric-desc" style="grid-column: 1/-1; padding: 14px;">Belum ada hasil terjemahan di folder output/.</div>';
      return;
    }

    files.forEach((f) => {
      const card = document.createElement('div');
      const isCbz = f.is_cbz;
      const isFolder = f.is_folder;
      card.className = `output-item-card ${isFolder ? 'is-folder' : ''}`;

      let thumbContent = '';
      if (isFolder) {
        thumbContent = f.thumb_url
          ? `<img src="${f.thumb_url}" class="output-thumb-mini" alt="thumb" />`
          : `<div class="output-thumb-mini" style="display: flex; align-items: center; justify-content: center; font-size: 1.4rem;">📁</div>`;
      } else if (isCbz) {
        thumbContent = `<div class="output-thumb-mini" style="display: flex; align-items: center; justify-content: center; font-size: 1.4rem;">📦</div>`;
      } else {
        thumbContent = `<img src="${f.url}" class="output-thumb-mini" alt="thumb" />`;
      }

      let actionsHtml = '';
      if (isFolder) {
        actionsHtml = `
          <button class="btn btn-xs btn-primary btn-read-chapter" data-chapter="${encodeURIComponent(f.name)}" title="Buka Pembaca Webtoon (Scroll Vertikal)">📖 Baca</button>
          <button class="btn btn-xs btn-secondary btn-sort-chapter" data-chapter="${encodeURIComponent(f.name)}" title="Susun & Urutkan Ulang Panel">🛠️ Susun</button>
          <a href="${f.zip_url || '#'}" class="btn btn-xs btn-outline" title="Download Semua Panel Chapter (ZIP)">📦 ZIP</a>
        `;
      } else if (isCbz) {
        actionsHtml = `<a href="${f.url}" download="${f.name}" class="btn btn-xs btn-primary" title="Download">⬇️</a>`;
      } else {
        actionsHtml = `
          <button class="btn btn-xs btn-outline btn-view-image" data-url="${f.url}" data-name="${f.name}" title="Lihat">👁️</button>
          <a href="${f.url}" download="${f.name}" class="btn btn-xs btn-primary" title="Download">⬇️</a>
        `;
      }

      const badgeHtml = isFolder ? `<span class="folder-badge-tag">CHAPTER</span>` : '';

      card.innerHTML = `
        ${thumbContent}
        <div class="output-item-info">
          ${badgeHtml}
          <div class="output-item-name" title="${f.name}">${f.name}</div>
          <div class="output-item-meta">${f.size_formatted}</div>
        </div>
        <div class="output-item-actions">
          ${actionsHtml}
        </div>
      `;

      outputFilesGrid.appendChild(card);
    });

    // Attach Reader Listeners
    document.querySelectorAll('.btn-read-chapter').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        const chapterName = decodeURIComponent(e.currentTarget.getAttribute('data-chapter'));
        openReader(chapterName);
      });
    });

    // Attach Sort Chapter Listeners
    document.querySelectorAll('.btn-sort-chapter').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        const chapterName = decodeURIComponent(e.currentTarget.getAttribute('data-chapter'));
        switchTab('sorter');
        loadChapterIntoSorter(chapterName);
      });
    });

    // Attach Lightbox Listeners
    document.querySelectorAll('.btn-view-image').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        const url = e.currentTarget.getAttribute('data-url');
        const name = e.currentTarget.getAttribute('data-name');
        openImageModal(url, name);
      });
    });

    document.querySelectorAll('.output-thumb-mini').forEach((img) => {
      img.addEventListener('click', (e) => {
        const card = e.currentTarget.closest('.output-item-card');
        const readBtn = card.querySelector('.btn-read-chapter');
        const viewBtn = card.querySelector('.btn-view-image');
        if (readBtn) {
          openReader(decodeURIComponent(readBtn.getAttribute('data-chapter')));
        } else if (viewBtn) {
          openImageModal(viewBtn.getAttribute('data-url'), viewBtn.getAttribute('data-name'));
        }
      });
    });
  }

  btnRefreshOutputFiles.addEventListener('click', () => {
    loadOutputFiles();
    showToast('Daftar file output diperbarui', 'info');
  });

  // -------------------------------------------------------------
  // PANEL SORTER CONTROLLER (MANUAL REORDERING)
  // -------------------------------------------------------------
  let draggedPanelIndex = null;

  function naturalSortCompare(a, b) {
    return a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' });
  }

  function _formatClientFileSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  async function loadSorterChaptersDropdown() {
    try {
      const res = await fetch('/api/output/chapters');
      if (!res.ok) return;
      const chapters = await res.json();
      sorterChapterSelect.innerHTML = '';
      if (!Array.isArray(chapters) || chapters.length === 0) {
        sorterChapterSelect.innerHTML = '<option value="">(Belum ada folder di output/)</option>';
        return;
      }
      chapters.forEach((ch) => {
        const opt = document.createElement('option');
        opt.value = ch.name;
        opt.textContent = `${ch.name} (${ch.panel_count} panel)`;
        sorterChapterSelect.appendChild(opt);
      });
    } catch (e) {
      console.warn('Gagal memuat dropdown chapter sorter:', e);
    }
  }

  if (btnSorterLoadChapter) {
    btnSorterLoadChapter.addEventListener('click', () => {
      const ch = sorterChapterSelect.value;
      if (!ch) {
        showToast('Pilih folder chapter terlebih dahulu!', 'warn');
        return;
      }
      loadChapterIntoSorter(ch);
    });
  }

  async function loadChapterIntoSorter(chapterName) {
    try {
      showToast(`Memuat panel chapter '${chapterName}' ke Sorter...`, 'info');
      const res = await fetch(`/api/output/chapter?name=${encodeURIComponent(chapterName)}`);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${res.statusText}`);
      }
      const data = await res.json();
      if (!data.panels || data.panels.length === 0) {
        showToast('Tidak ada panel pada chapter ini!', 'error');
        return;
      }
      state.sorterPanels = data.panels.map((p, i) => ({
        id: `panel_${Date.now()}_${i}_${Math.random().toString(36).substr(2, 5)}`,
        name: p.name,
        url: p.url,
        sizeFormatted: p.size_formatted,
      }));
      renderSorterGrid();
      showToast(`Berhasil memuat ${state.sorterPanels.length} panel! Anda sekarang bisa merapikan urutannya.`, 'success');
    } catch (err) {
      showToast('Gagal memuat panel chapter: ' + err.message, 'error');
    }
  }

  // Multi-file upload handlers
  if (sorterDropzone) {
    sorterDropzone.addEventListener('click', () => {
      sorterFileInput.click();
    });

    sorterDropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      sorterDropzone.classList.add('dragover');
    });

    sorterDropzone.addEventListener('dragleave', () => {
      sorterDropzone.classList.remove('dragover');
    });

    sorterDropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      sorterDropzone.classList.remove('dragover');
      if (e.dataTransfer && e.dataTransfer.files.length > 0) {
        handleSorterUploadFiles(e.dataTransfer.files);
      }
    });
  }

  if (sorterFileInput) {
    sorterFileInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files.length > 0) {
        handleSorterUploadFiles(e.target.files);
        sorterFileInput.value = '';
      }
    });
  }

  function handleSorterUploadFiles(fileList) {
    const validExts = ['.jpg', '.jpeg', '.png', '.webp'];
    const added = [];
    Array.from(fileList).forEach((file) => {
      const lower = file.name.toLowerCase();
      if (validExts.some((ext) => lower.endsWith(ext))) {
        added.push({
          id: `upload_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`,
          name: file.name,
          url: URL.createObjectURL(file),
          fileObj: file,
          sizeFormatted: _formatClientFileSize(file.size),
        });
      }
    });

    if (added.length === 0) {
      showToast('Tidak ada file gambar yang valid (JPG/PNG/WEBP).', 'warn');
      return;
    }

    // Sort added files naturally before appending
    added.sort(naturalSortCompare);
    state.sorterPanels = state.sorterPanels.concat(added);
    renderSorterGrid();
    showToast(`Ditambahkan ${added.length} gambar ke daftar panel!`, 'success');
  }

  function movePanel(fromIndex, toIndex) {
    if (fromIndex === toIndex) return;
    if (toIndex < 0 || toIndex >= state.sorterPanels.length) return;
    const item = state.sorterPanels.splice(fromIndex, 1)[0];
    state.sorterPanels.splice(toIndex, 0, item);
    renderSorterGrid();
  }

  function renderSorterGrid() {
    if (!sorterPanelsGrid) return;
    sorterPanelsGrid.innerHTML = '';
    const total = state.sorterPanels.length;
    if (sorterCountLabel) sorterCountLabel.textContent = total;

    if (total === 0) {
      sorterPanelsGrid.innerHTML = `
        <div id="sorter-empty-state" class="sorter-empty-state">
          <div class="empty-icon">🖼️</div>
          <h3 class="empty-title">Belum Ada Panel yang Dimuat</h3>
          <p class="empty-desc">Pilih file gambar dari komputer (Opsi 1) atau pilih chapter komik (Opsi 2) di atas untuk mulai menyusun urutan panel.</p>
        </div>
      `;
      return;
    }

    state.sorterPanels.forEach((p, idx) => {
      const card = document.createElement('div');
      card.className = 'panel-sort-card';
      card.setAttribute('draggable', 'true');
      card.setAttribute('data-index', idx);

      card.innerHTML = `
        <div class="panel-card-header">
          <span class="panel-drag-handle" title="Tarik untuk geser posisi">⋮⋮</span>
          <span class="panel-number-badge">#${idx + 1}</span>
          <button class="panel-btn-del" title="Hapus panel ini dari urutan" data-index="${idx}">✕</button>
        </div>
        <div class="panel-card-thumb-wrap">
          <img src="${p.url}" class="panel-card-thumb" alt="${p.name}" loading="lazy" />
        </div>
        <div class="panel-card-meta" title="${p.name}">${p.name}</div>
        <div class="panel-card-controls">
          <button class="panel-card-btn-move btn-move-prev" title="Geser ke kiri / naik" data-index="${idx}" ${idx === 0 ? 'disabled style="opacity:0.3;"' : ''}>⬅️</button>
          <div class="panel-pos-wrap">
            <span>Pos:</span>
            <input type="number" min="1" max="${total}" class="panel-pos-input" value="${idx + 1}" data-index="${idx}" />
          </div>
          <button class="panel-card-btn-move btn-move-next" title="Geser ke kanan / turun" data-index="${idx}" ${idx === total - 1 ? 'disabled style="opacity:0.3;"' : ''}>➡️</button>
        </div>
      `;

      // Drag & Drop reordering
      card.addEventListener('dragstart', (e) => {
        draggedPanelIndex = idx;
        card.classList.add('dragging');
        e.dataTransfer.effectAllowed = 'move';
        e.dataTransfer.setData('text/plain', idx);
      });

      card.addEventListener('dragend', () => {
        card.classList.remove('dragging');
        document.querySelectorAll('.panel-sort-card').forEach((c) => c.classList.remove('drag-over'));
      });

      card.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        card.classList.add('drag-over');
      });

      card.addEventListener('dragleave', () => {
        card.classList.remove('drag-over');
      });

      card.addEventListener('drop', (e) => {
        e.preventDefault();
        card.classList.remove('drag-over');
        if (draggedPanelIndex !== null && draggedPanelIndex !== idx) {
          movePanel(draggedPanelIndex, idx);
        }
      });

      // Controls
      const btnPrev = card.querySelector('.btn-move-prev');
      const btnNext = card.querySelector('.btn-move-next');
      const btnDel = card.querySelector('.panel-btn-del');
      const posInput = card.querySelector('.panel-pos-input');

      btnPrev.addEventListener('click', (e) => {
        e.stopPropagation();
        movePanel(idx, idx - 1);
      });

      btnNext.addEventListener('click', (e) => {
        e.stopPropagation();
        movePanel(idx, idx + 1);
      });

      btnDel.addEventListener('click', (e) => {
        e.stopPropagation();
        state.sorterPanels.splice(idx, 1);
        renderSorterGrid();
      });

      posInput.addEventListener('change', (e) => {
        e.stopPropagation();
        let targetPos = parseInt(e.target.value, 10);
        if (isNaN(targetPos)) return;
        targetPos = Math.max(1, Math.min(total, targetPos));
        movePanel(idx, targetPos - 1);
      });

      posInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          posInput.blur();
        }
      });

      sorterPanelsGrid.appendChild(card);
    });
  }

  // Sorter Header Action Buttons
  if (btnSorterReverse) {
    btnSorterReverse.addEventListener('click', () => {
      if (state.sorterPanels.length === 0) return;
      state.sorterPanels.reverse();
      renderSorterGrid();
      showToast('Urutan panel dibalik (1 ↔ N)', 'info');
    });
  }

  if (btnSorterClear) {
    btnSorterClear.addEventListener('click', () => {
      if (state.sorterPanels.length === 0) return;
      if (confirm('Yakin ingin mereset/mengosongkan semua panel yang sedang disusun?')) {
        state.sorterPanels = [];
        renderSorterGrid();
        showToast('Panel dikosongkan.', 'info');
      }
    });
  }

  if (btnSorterViewWebtoon) {
    btnSorterViewWebtoon.addEventListener('click', () => {
      if (state.sorterPanels.length === 0) {
        showToast('Belum ada panel yang disusun! Upload gambar atau muat chapter terlebih dahulu.', 'warn');
        return;
      }
      openReaderWithCustomPanels(state.sorterPanels, 'Urutan Panel Kustom');
    });
  }

  if (btnSorterDownloadZip) {
    btnSorterDownloadZip.addEventListener('click', async () => {
      if (state.sorterPanels.length === 0) {
        showToast('Belum ada panel yang disusun untuk didownload.', 'warn');
        return;
      }
      await downloadCustomSortedZip(state.sorterPanels);
    });
  }

  // -------------------------------------------------------------
  // WEBTOON FULLSCREEN VERTICAL READER CONTROLLER
  // -------------------------------------------------------------
  let currentReaderChapter = '';

  async function loadChaptersList() {
    try {
      const res = await fetch('/api/output/chapters');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const chapters = await res.json();
      readerChapterSelect.innerHTML = '';
      if (!Array.isArray(chapters) || chapters.length === 0) {
        readerChapterSelect.innerHTML = '<option value="">(Tidak ada chapter di output)</option>';
        return [];
      }
      chapters.forEach((ch) => {
        const opt = document.createElement('option');
        opt.value = ch.name;
        opt.textContent = `${ch.name} (${ch.panel_count} panel)`;
        readerChapterSelect.appendChild(opt);
      });
      return chapters;
    } catch (err) {
      console.warn('Gagal memuat daftar chapter:', err);
      return [];
    }
  }

  async function openReader(chapterName) {
    const chapters = await loadChaptersList();
    if (!chapterName) {
      if (!chapters || chapters.length === 0) {
        showToast('Belum ada chapter/folder komik di folder output! Silakan gunakan tab Susun & Baca Panel untuk upload manual.', 'error');
        switchTab('sorter');
        return;
      }
      chapterName = chapters[0].name;
    }

    currentReaderChapter = chapterName;
    readerChapterSelect.value = chapterName;
    webtoonReaderOverlay.classList.remove('hidden');
    document.body.style.overflow = 'hidden';

    // Set download zip button handlers
    const zipUrl = `/api/output/chapter/download-zip?name=${encodeURIComponent(currentReaderChapter)}`;
    btnReaderDownloadZip.onclick = () => {
      window.location.href = zipUrl;
    };
    btnEndCardDownload.onclick = () => {
      window.location.href = zipUrl;
    };

    loadChapterPanels(chapterName);
  }

  function openReaderWithCustomPanels(panelsArray, title = 'Webtoon Reader') {
    currentReaderChapter = title;
    readerChapterSelect.innerHTML = `<option value="custom">${title} (${panelsArray.length} panel)</option>`;
    webtoonReaderOverlay.classList.remove('hidden');
    document.body.style.overflow = 'hidden';

    btnReaderDownloadZip.onclick = () => downloadCustomSortedZip(panelsArray);
    btnEndCardDownload.onclick = btnReaderDownloadZip.onclick;

    renderPanelsIntoReaderStrip(panelsArray);
  }

  function renderPanelsIntoReaderStrip(panels) {
    readerStrip.innerHTML = '';
    readerScrollContainer.scrollTop = 0;
    readerCurrentIndex.textContent = '1';
    readerTotalPanels.textContent = panels.length;

    panels.forEach((p, idx) => {
      const panelItem = document.createElement('div');
      panelItem.className = 'reader-panel-item';
      panelItem.setAttribute('data-index', idx + 1);

      const img = document.createElement('img');
      img.className = 'reader-panel-img';
      img.alt = p.name || `Panel ${idx + 1}`;
      img.loading = idx < 3 ? 'eager' : 'lazy';
      img.src = p.url;

      const badge = document.createElement('div');
      badge.className = 'reader-panel-badge';
      badge.textContent = `#${idx + 1}`;

      panelItem.appendChild(img);
      panelItem.appendChild(badge);
      readerStrip.appendChild(panelItem);
    });

    readerEndCard.classList.remove('hidden');
  }

  async function downloadCustomSortedZip(panels) {
    showToast('Menyiapkan file ZIP chapter...', 'info');
    try {
      const payloadPanels = [];
      for (const p of panels) {
        if (p.fileObj) {
          const b64 = await readFileAsBase64(p.fileObj);
          payloadPanels.push({ name: p.name, data: b64 });
        } else if (p.url) {
          payloadPanels.push({ name: p.name, url: p.url });
        }
      }

      const res = await fetch('/api/output/download-custom-zip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          chapter_name: currentReaderChapter || 'webtoon_chapter',
          panels: payloadPanels,
        }),
      });

      if (!res.ok) throw new Error('Gagal membuat ZIP dari server.');
      const blob = await res.blob();
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `${(currentReaderChapter || 'chapter').replace(/[\/\\:*?"<>|]/g, '_')}_sorted.zip`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      showToast('File ZIP chapter berhasil diunduh!', 'success');
    } catch (e) {
      showToast('Gagal mengunduh ZIP: ' + e.message, 'error');
    }
  }

  function readFileAsBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  function closeReader() {
    webtoonReaderOverlay.classList.add('hidden');
    document.body.style.overflow = '';
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    }
  }

  async function loadChapterPanels(chapterName) {
    readerStrip.innerHTML = `
      <div class="reader-loading">
        <div class="spinner"></div>
        <p>Memuat panel komik dari chapter '${chapterName}'...</p>
      </div>
    `;
    readerEndCard.classList.add('hidden');
    readerScrollContainer.scrollTop = 0;
    readerCurrentIndex.textContent = '1';
    readerTotalPanels.textContent = '0';

    try {
      const res = await fetch(`/api/output/chapter?name=${encodeURIComponent(chapterName)}`);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${res.statusText}`);
      }
      let data;
      try {
        data = await res.json();
      } catch (jsonErr) {
        throw new Error('Respons server bukan JSON valid. Pastikan server GUI berjalan dengan versi terbaru.');
      }

      if (!data.panels || data.panels.length === 0) {
        readerStrip.innerHTML = `
          <div class="reader-loading">
            <p>⚠️ Tidak ada file gambar panel di folder chapter ini.</p>
          </div>
        `;
        return;
      }

      renderPanelsIntoReaderStrip(data.panels);
    } catch (err) {
      readerStrip.innerHTML = `
        <div class="reader-loading">
          <p>❌ Gagal memuat panel: ${err.message}</p>
          <button class="btn btn-sm btn-outline mt-3" onclick="location.reload()">Muat Ulang Halaman</button>
        </div>
      `;
    }
  }

  // Scroll Progress Tracker
  let scrollThrottleTimer = null;
  readerScrollContainer.addEventListener('scroll', () => {
    if (scrollThrottleTimer) return;
    scrollThrottleTimer = setTimeout(() => {
      scrollThrottleTimer = null;
      updateActivePanelIndex();
    }, 80);
  });

  function updateActivePanelIndex() {
    const panels = readerStrip.querySelectorAll('.reader-panel-item');
    if (panels.length === 0) return;

    const containerTop = readerScrollContainer.getBoundingClientRect().top;
    let currentIdx = 1;

    for (let i = 0; i < panels.length; i++) {
      const rect = panels[i].getBoundingClientRect();
      if (rect.bottom > containerTop + 60) {
        currentIdx = i + 1;
        break;
      }
    }
    readerCurrentIndex.textContent = currentIdx;
  }

  // Reader Event Listeners
  if (btnQuickRead) {
    btnQuickRead.addEventListener('click', () => openReader());
  }

  btnCloseReader.addEventListener('click', closeReader);
  btnEndCardClose.addEventListener('click', closeReader);

  if (btnReaderEditOrder) {
    btnReaderEditOrder.addEventListener('click', () => {
      closeReader();
      switchTab('sorter');
      if (currentReaderChapter && currentReaderChapter !== 'Urutan Panel Kustom' && currentReaderChapter !== 'custom') {
        loadChapterIntoSorter(currentReaderChapter);
      }
    });
  }

  readerChapterSelect.addEventListener('change', (e) => {
    const ch = e.target.value;
    if (ch && ch !== 'custom') {
      currentReaderChapter = ch;
      btnReaderDownloadZip.onclick = () => {
        window.location.href = `/api/output/chapter/download-zip?name=${encodeURIComponent(currentReaderChapter)}`;
      };
      btnEndCardDownload.onclick = btnReaderDownloadZip.onclick;
      loadChapterPanels(ch);
    }
  });

  readerWidthSelect.addEventListener('change', (e) => {
    readerStrip.style.maxWidth = e.target.value;
  });

  btnReaderTop.addEventListener('click', () => {
    readerScrollContainer.scrollTo({ top: 0, behavior: 'smooth' });
  });

  btnEndCardTop.addEventListener('click', () => {
    readerScrollContainer.scrollTo({ top: 0, behavior: 'smooth' });
  });

  btnReaderFloatTop.addEventListener('click', () => {
    readerScrollContainer.scrollTo({ top: 0, behavior: 'smooth' });
  });

  btnReaderBottom.addEventListener('click', () => {
    readerScrollContainer.scrollTo({ top: readerScrollContainer.scrollHeight, behavior: 'smooth' });
  });

  btnReaderFloatBottom.addEventListener('click', () => {
    readerScrollContainer.scrollTo({ top: readerScrollContainer.scrollHeight, behavior: 'smooth' });
  });

  btnReaderFs.addEventListener('click', () => {
    if (!document.fullscreenElement) {
      webtoonReaderOverlay.requestFullscreen().catch(() => {});
    } else {
      document.exitFullscreen().catch(() => {});
    }
  });

  // Global Keyboard Navigation for Webtoon Reader
  window.addEventListener('keydown', (e) => {
    if (webtoonReaderOverlay.classList.contains('hidden')) return;

    if (e.key === 'Escape') {
      closeReader();
    } else if (e.key === 'ArrowDown' || e.key === 'j') {
      readerScrollContainer.scrollBy({ top: 280, behavior: 'smooth' });
      e.preventDefault();
    } else if (e.key === 'ArrowUp' || e.key === 'k') {
      readerScrollContainer.scrollBy({ top: -280, behavior: 'smooth' });
      e.preventDefault();
    } else if (e.key === 'PageDown' || e.key === ' ') {
      readerScrollContainer.scrollBy({ top: window.innerHeight * 0.85, behavior: 'smooth' });
      e.preventDefault();
    } else if (e.key === 'PageUp') {
      readerScrollContainer.scrollBy({ top: -window.innerHeight * 0.85, behavior: 'smooth' });
      e.preventDefault();
    } else if (e.key === 'Home') {
      readerScrollContainer.scrollTo({ top: 0, behavior: 'smooth' });
      e.preventDefault();
    } else if (e.key === 'End') {
      readerScrollContainer.scrollTo({ top: readerScrollContainer.scrollHeight, behavior: 'smooth' });
      e.preventDefault();
    } else if (e.key === 'f' || e.key === 'F') {
      if (document.activeElement?.tagName !== 'INPUT' && document.activeElement?.tagName !== 'SELECT') {
        if (!document.fullscreenElement) {
          webtoonReaderOverlay.requestFullscreen().catch(() => {});
        } else {
          document.exitFullscreen().catch(() => {});
        }
      }
    }
  });

  // -------------------------------------------------------------
  // LIGHTBOX MODAL
  // -------------------------------------------------------------
  function openImageModal(url, title) {
    modalTitle.textContent = title;
    modalImg.src = url;
    modalDownloadBtn.href = url;
    modalDownloadBtn.download = title;
    imageModal.showModal();
  }

  btnCloseModal.addEventListener('click', () => imageModal.close());
  imageModal.addEventListener('click', (e) => {
    if (e.target === imageModal) imageModal.close();
  });

  // -------------------------------------------------------------
  // OPEN EXPLORER FOLDER
  // -------------------------------------------------------------
  btnOpenOutputFolder.addEventListener('click', async () => {
    try {
      await fetch('/api/open-folder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ folder: 'output' }),
      });
      showToast('Membuka folder output di Windows Explorer...', 'info');
    } catch (err) {
      showToast('Gagal membuka folder: ' + err.message, 'error');
    }
  });

  // -------------------------------------------------------------
  // DRAG & DROP / FILE UPLOAD
  // -------------------------------------------------------------
  dropzone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropzone.classList.add('dragover');
  });

  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));

  dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  });

  fileUploadInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
      handleFileUpload(e.target.files[0]);
    }
  });

  async function handleFileUpload(file) {
    uploadStatusBox.classList.remove('hidden');
    uploadFilename.textContent = file.name;
    uploadProgressText.textContent = 'Mengunggah ke folder input/...';

    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const payload = {
          filename: file.name,
          data: reader.result,
        };
        const res = await fetch('/api/upload', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (data.success) {
          uploadProgressText.textContent = `✅ Berhasil disimpan (${data.size_formatted})`;
          showToast(`File ${data.filename} berhasil diunggah!`, 'success');
          await loadInputFiles();
          selectInputFile.value = data.filename;
          updateSelectedInputThumbnail();
        } else {
          uploadProgressText.textContent = `❌ Gagal: ${data.error}`;
        }
      } catch (err) {
        uploadProgressText.textContent = `❌ Error: ${err.message}`;
      }
    };
    reader.readAsDataURL(file);
  }

  // -------------------------------------------------------------
  // START TRANSLATION JOB
  // -------------------------------------------------------------
  btnStartTranslate.addEventListener('click', async () => {
    let targetType = state.activeMode;
    let targetValue = '';

    if (targetType === 'file') {
      targetValue = selectInputFile.value;
      if (!targetValue) {
        showToast('Pilih gambar yang ingin diterjemahkan terlebih dahulu!', 'error');
        return;
      }
      targetType = 'single';
    } else if (targetType === 'all') {
      targetType = 'all_input';
    } else if (targetType === 'upload') {
      targetValue = uploadFilename.textContent;
      if (!targetValue || targetValue === '-') {
        showToast('Pilih atau drop file gambar untuk diunggah terlebih dahulu!', 'error');
        return;
      }
      targetType = 'single';
    } else if (targetType === 'url') {
      targetValue = inputUrlTarget.value.trim();
      if (!targetValue) {
        showToast('Masukkan link URL komik/webtoon terlebih dahulu!', 'error');
        return;
      }
    }

    const payload = {
      target_type: targetType,
      target_value: targetValue,
      re_stitch: checkReStitch.checked,
      create_cbz: checkCreateCbz.checked,
      allow_manual_cf: checkCfManual ? checkCfManual.checked : true,
      model_name: studioModelSelect.value,
      provider: studioProviderSelect.value,
    };

    btnStartTranslate.classList.add('hidden');
    btnCancelTranslate.classList.remove('hidden');
    systemStatusText.textContent = 'Menerjemahkan Komik...';

    // Clear logs
    consoleLogsContainer.innerHTML = '';
    addConsoleLog('info', `🚀 Memulai proses terjemahan untuk target: ${targetValue || 'Semua file di input/'}`);

    try {
      const res = await fetch('/api/translation/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.success) {
        showToast('Proses terjemahan komik dimulai!', 'success');
        startProgressPolling();
      } else {
        showToast(data.message, 'error');
        btnStartTranslate.classList.remove('hidden');
        btnCancelTranslate.classList.add('hidden');
      }
    } catch (err) {
      showToast('Gagal memulai terjemahan: ' + err.message, 'error');
      btnStartTranslate.classList.remove('hidden');
      btnCancelTranslate.classList.add('hidden');
    }
  });

  // -------------------------------------------------------------
  // CANCEL TRANSLATION JOB
  // -------------------------------------------------------------
  btnCancelTranslate.addEventListener('click', async () => {
    btnCancelTranslate.disabled = true;
    try {
      await fetch('/api/translation/cancel', { method: 'POST' });
      showToast('Perintah pembatalan dikirim...', 'info');
    } catch (err) {
      showToast('Gagal membatalkan: ' + err.message, 'error');
    }
  });

  // -------------------------------------------------------------
  // PROGRESS POLLING & REAL-TIME UPDATES
  // -------------------------------------------------------------
  function startProgressPolling() {
    if (state.pollTimer) clearInterval(state.pollTimer);

    state.pollTimer = setInterval(async () => {
      try {
        const res = await fetch('/api/translation/status');
        const status = await res.json();
        updateStudioProgress(status);

        if (!status.is_running) {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          btnStartTranslate.classList.remove('hidden');
          btnCancelTranslate.classList.add('hidden');
          btnCancelTranslate.disabled = false;
          systemStatusText.textContent = 'Studio Siap';
          loadOutputFiles();

          if (status.stage === 'done') {
            showToast('🎉 Penerjemahan komik selesai!', 'success');
          } else if (status.stage === 'cancelled') {
            showToast('Proses telah dihentikan.', 'info');
          } else if (status.stage === 'error') {
            showToast(status.status_message, 'error');
          }
        }
      } catch (err) {
        console.error('Error polling status:', err);
      }
    }, 800);
  }

  function updateStudioProgress(status) {
    const pct = status.progress || 0;
    studioProgressFill.style.width = `${pct}%`;
    studioPctLabel.textContent = `${pct}%`;
    studioSubtitleStatus.textContent = status.status_message || 'Sedang memproses...';
    studioStageLabel.textContent = `Tahap: ${(status.stage || 'idle').toUpperCase()}`;
    studioTimer.textContent = `${status.elapsed_sec || 0}s`;

    // Update Stepper
    updateStepper(status.stage);

    // Update Console Logs
    const logs = status.logs || [];
    if (logs.length > state.lastLogCount) {
      for (let i = state.lastLogCount; i < logs.length; i++) {
        const l = logs[i];
        addConsoleLog(l.level, `[${l.time}] ${l.message}`);
      }
      state.lastLogCount = logs.length;
    }
  }

  function updateStepper(stage) {
    const steps = [
      { el: stepSlice, activeStages: ['slicing'], doneStages: ['translating', 'cleaning', 'typesetting', 'stitching', 'done'] },
      { el: stepOcr, activeStages: ['translating'], doneStages: ['cleaning', 'typesetting', 'stitching', 'done'] },
      { el: stepClean, activeStages: ['cleaning'], doneStages: ['typesetting', 'stitching', 'done'] },
      { el: stepTypeset, activeStages: ['typesetting'], doneStages: ['stitching', 'done'] },
      { el: stepStitch, activeStages: ['stitching'], doneStages: ['done'] },
    ];

    steps.forEach((s) => {
      s.el.classList.remove('active', 'done');
      if (s.doneStages.includes(stage)) {
        s.el.classList.add('done');
      } else if (s.activeStages.includes(stage)) {
        s.el.classList.add('active');
      }
    });
  }

  function addConsoleLog(level, text) {
    const line = document.createElement('div');
    line.className = `log-line log-${level}`;
    line.textContent = text;
    consoleLogsContainer.appendChild(line);
    consoleLogsContainer.scrollTop = consoleLogsContainer.scrollHeight;
  }

  btnClearLogs.addEventListener('click', () => {
    consoleLogsContainer.innerHTML = '';
    state.lastLogCount = 0;
  });

  // -------------------------------------------------------------
  // MONITOR SECTION LOGIC
  // -------------------------------------------------------------
  async function loadInitialEnv() {
    try {
      const res = await fetch('/api/env');
      if (!res.ok) throw new Error('Gagal mengambil data konfigurasi');
      const data = await res.json();
      state.env = data;
      state.candidateModels = data.candidate_models || [];

      // Update Form Inputs
      envTargetLang.value = data.target_lang || 'Indonesian';
      envProviderSelect.value = data.translation_provider || 'auto';
      studioProviderSelect.value = data.translation_provider || 'auto';
      envDeeplKey.value = data.deepl_api_key || '';
      metricProviderName.textContent = (data.translation_provider || 'auto').toUpperCase();

      populateModelSelects(state.candidateModels, data.model_name);

      // Check if job is currently running on server
      const statusRes = await fetch('/api/translation/status');
      const status = await statusRes.json();
      if (status.is_running) {
        btnStartTranslate.classList.add('hidden');
        btnCancelTranslate.classList.remove('hidden');
        startProgressPolling();
      }
    } catch (err) {
      showToast('Gagal terhubung ke API backend: ' + err.message, 'error');
    }
  }

  function populateModelSelects(models, activeModel) {
    envModelSelect.innerHTML = '';
    sandboxModel.innerHTML = '';
    studioModelSelect.innerHTML = '';

    models.forEach((m) => {
      const opt = document.createElement('option');
      opt.value = m.id;
      const tag = m.tier === 'recommended' ? ' [⭐ Rekomendasi]' : m.tier === 'latest' ? ' [🚀 Terbaru]' : '';
      opt.textContent = `${m.name} (${m.id})${tag}`;
      if (m.id === activeModel) opt.selected = true;

      envModelSelect.appendChild(opt);
      sandboxModel.appendChild(opt.cloneNode(true));
      studioModelSelect.appendChild(opt.cloneNode(true));
    });
  }

  async function scanAllApis() {
    if (state.isScanning) return;
    state.isScanning = true;
    if (iconRefresh) iconRefresh.classList.add('spinning');
    btnCheckAll.disabled = true;

    try {
      const res = await fetch('/api/check-all', { method: 'POST' });
      const data = await res.json();
      state.scanData = data;
      state.env = data.env;
      renderAllMonitor(data);
      showToast('Pemeriksaan status API selesai!', 'success');
    } catch (err) {
      showToast('Error scan API: ' + err.message, 'error');
    } finally {
      state.isScanning = false;
      if (iconRefresh) iconRefresh.classList.remove('spinning');
      btnCheckAll.disabled = false;
    }
  }

  function renderAllMonitor(data) {
    const keys = data.gemini || [];
    const deepl = data.deepl || {};
    const mymemory = data.mymemory || {};

    metricKeysCount.textContent = keys.length;
    const activeKeysCount = keys.filter((k) => k.status === 'active').length;
    metricKeysBadge.className = activeKeysCount > 0 ? 'badge badge-success' : 'badge badge-danger';
    metricKeysBadge.textContent = `${activeKeysCount}/${keys.length} Sehat`;

    metricActiveModel.textContent = data.env.model_name;

    if (deepl.configured && deepl.status === 'active') {
      metricDeeplRemaining.textContent = `${(deepl.remaining / 1000).toFixed(0)}k`;
      metricDeeplProgress.style.width = `${Math.min(100, deepl.percent_used)}%`;
      metricDeeplSub.textContent = `${deepl.percent_used}% terpakai (${deepl.remaining.toLocaleString()} tersisa)`;
      metricDeeplBadge.className = 'badge badge-success';
      metricDeeplBadge.textContent = deepl.tier;
    } else if (!deepl.configured) {
      metricDeeplRemaining.textContent = 'Nonaktif';
      metricDeeplBadge.className = 'badge badge-neutral';
      metricDeeplBadge.textContent = 'Belum Ada Key';
    } else {
      metricDeeplRemaining.textContent = 'Error';
      metricDeeplBadge.className = 'badge badge-danger';
      metricDeeplBadge.textContent = 'Limit';
    }

    metricProviderName.textContent = (data.env.translation_provider || 'auto').toUpperCase();

    renderGeminiKeysList(keys);
    renderModelsMatrix(data.candidate_models || [], keys, data.model_benchmark || {});
    renderDeepLDetails(deepl);
    renderMyMemoryDetails(mymemory);
    matrixTimestamp.textContent = `Update: ${data.timestamp || 'Baru Saja'}`;
  }

  function renderGeminiKeysList(keys) {
    geminiKeysList.innerHTML = '';
    keys.forEach((k, idx) => {
      const card = document.createElement('div');
      card.className = 'key-card';
      const isOk = k.status === 'active';
      const statusBadge = isOk
        ? `<span class="badge badge-success">🟢 Aktif (200 OK)</span>`
        : `<span class="badge badge-warning">🟡 ${k.status}</span>`;

      card.innerHTML = `
        <div class="key-card-info">
          <div class="key-index">#${idx + 1}</div>
          <div>
            <div class="key-token">${k.masked}</div>
            <div class="key-status-details">
              ${statusBadge}
              <span class="latency-chip">${k.latency_ms > 0 ? k.latency_ms + ' ms' : '-'}</span>
              <span class="metric-desc" style="font-size: 0.76rem;">${k.message || ''}</span>
            </div>
          </div>
        </div>
        <div class="key-actions">
          <button class="btn btn-xs btn-outline btn-test-single-key" data-key="${k.key}">Test</button>
          <button class="btn btn-xs btn-ghost btn-delete-key" data-index="${idx}" style="color: var(--accent-rose)">Hapus</button>
        </div>
      `;
      geminiKeysList.appendChild(card);
    });

    document.querySelectorAll('.btn-test-single-key').forEach((btn) => {
      btn.addEventListener('click', async (e) => {
        const rawKey = e.currentTarget.getAttribute('data-key');
        btn.textContent = '...';
        btn.disabled = true;
        try {
          const r = await fetch('/api/check-gemini-key', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ key: rawKey }),
          });
          const resKey = await r.json();
          showToast(`Hasil: ${resKey.message}`, resKey.status === 'active' ? 'success' : 'error');
          scanAllApis();
        } finally {
          btn.textContent = 'Test';
          btn.disabled = false;
        }
      });
    });

    document.querySelectorAll('.btn-delete-key').forEach((btn) => {
      btn.addEventListener('click', async (e) => {
        const idx = parseInt(e.currentTarget.getAttribute('data-index'), 10);
        if (confirm(`Hapus Key #${idx + 1} dari .env?`)) {
          state.env.gemini_keys.splice(idx, 1);
          await saveEnvDirect(state.env);
          showToast(`Key #${idx + 1} dihapus`, 'success');
          scanAllApis();
        }
      });
    });
  }

  function renderModelsMatrix(candidateModels, keys, modelBenchmark = {}) {
    modelsMatrixGrid.innerHTML = '';
    const activeModelName = state.env.model_name;

    candidateModels.forEach((m) => {
      const card = document.createElement('div');
      const isCurrentActive = m.id === activeModelName;
      card.className = `model-card ${m.tier === 'recommended' ? 'recommended-model' : ''}`;
      const mInfo = modelBenchmark[m.id] || (keys[0] && keys[0].models && keys[0].models[m.id]);

      let statusBadge = '<span class="badge badge-neutral">Standby</span>';
      if (mInfo && mInfo.status === 'available') {
        statusBadge = `<span class="badge badge-success">🟢 Siap Pakai &bull; ${mInfo.latency_ms}ms</span>`;
      } else if (mInfo && mInfo.status === 'quota_exceeded') {
        statusBadge = `<span class="badge badge-warning">🟡 Kuota Habis (429)</span>`;
      } else if (mInfo && mInfo.status === 'not_found') {
        statusBadge = `<span class="badge badge-danger">🔴 Tidak Tersedia (404)</span>`;
      } else if (mInfo && mInfo.status === 'busy') {
        statusBadge = `<span class="badge badge-warning">🟡 Server Sibuk (503)</span>`;
      }

      card.innerHTML = `
        <div>
          <div class="model-header">
            <div>
              <div class="model-title">${m.name} ${m.tier === 'recommended' ? '⭐' : ''}</div>
              <div class="model-id">${m.id}</div>
            </div>
            ${isCurrentActive ? '<span class="badge badge-cyan">AKTIF</span>' : ''}
          </div>
          <p class="model-desc">${m.desc}</p>
        </div>
        <div class="model-footer">
          ${statusBadge}
          <button class="btn btn-xs btn-outline btn-use-model" data-model="${m.id}">
            ${isCurrentActive ? 'Terpilih' : 'Pilih'}
          </button>
        </div>
      `;
      modelsMatrixGrid.appendChild(card);
    });

    document.querySelectorAll('.btn-use-model').forEach((btn) => {
      btn.addEventListener('click', async (e) => {
        const selectedModel = e.currentTarget.getAttribute('data-model');
        state.env.model_name = selectedModel;
        envModelSelect.value = selectedModel;
        studioModelSelect.value = selectedModel;
        await saveEnvDirect(state.env);
        showToast(`Model diubah ke: ${selectedModel}`, 'success');
        scanAllApis();
      });
    });
  }

  function renderDeepLDetails(deepl) {
    if (!deepl.configured) {
      deeplStatusBadge.className = 'badge badge-neutral';
      deeplStatusBadge.textContent = 'Belum Ada Key';
      return;
    }
    if (deepl.status === 'active') {
      deeplStatusBadge.className = 'badge badge-success';
      deeplStatusBadge.textContent = '🟢 Aktif';
      deeplUsageNumbers.textContent = `${deepl.character_count.toLocaleString()} / ${deepl.character_limit.toLocaleString()}`;
      deeplBarFill.style.width = `${Math.min(100, deepl.percent_used)}%`;
      deeplPctText.textContent = `${deepl.percent_used}% digunakan`;
      deeplRemainingText.textContent = `${deepl.remaining.toLocaleString()} tersisa`;
      deeplLatencyChip.textContent = `${deepl.latency_ms} ms`;
    } else {
      deeplStatusBadge.className = 'badge badge-danger';
      deeplStatusBadge.textContent = `🔴 ${deepl.status}`;
    }
  }

  function renderMyMemoryDetails(mymemory) {
    if (mymemory.status === 'active') {
      mymemoryStatusBadge.className = 'badge badge-success';
      mymemoryStatusBadge.textContent = '🟢 Online (Gratis)';
      mymemoryLatencyChip.textContent = `${mymemory.latency_ms} ms`;
    } else {
      mymemoryStatusBadge.className = 'badge badge-warning';
      mymemoryStatusBadge.textContent = '🟡 Cek Jaringan';
    }
  }

  // Add Key
  btnOpenAddKey.addEventListener('click', () => {
    addKeyContainer.classList.toggle('hidden');
    if (!addKeyContainer.classList.contains('hidden')) inputNewKey.focus();
  });
  btnCancelAddKey.addEventListener('click', () => {
    addKeyContainer.classList.add('hidden');
    inputNewKey.value = '';
  });
  btnSubmitAddKey.addEventListener('click', async () => {
    const newKey = inputNewKey.value.trim();
    if (!newKey) return;
    state.env.gemini_keys.push(newKey);
    await saveEnvDirect(state.env);
    showToast('Key baru ditambahkan!', 'success');
    addKeyContainer.classList.add('hidden');
    inputNewKey.value = '';
    scanAllApis();
  });

  // Auto-optimize
  btnAutoOptimize.addEventListener('click', async () => {
    btnAutoOptimize.disabled = true;
    try {
      const res = await fetch('/api/auto-optimize', { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        showToast(data.message, 'success');
        state.env = data.env;
        envModelSelect.value = data.env.model_name;
        studioModelSelect.value = data.env.model_name;
        scanAllApis();
      }
    } finally {
      btnAutoOptimize.disabled = false;
    }
  });

  // Sandbox
  document.querySelectorAll('.chip-btn').forEach((c) => {
    c.addEventListener('click', () => { sandboxInput.value = c.getAttribute('data-text'); });
  });

  btnRunSandbox.addEventListener('click', async () => {
    const text = sandboxInput.value.trim();
    if (!text) return;
    btnRunSandbox.disabled = true;
    try {
      const res = await fetch('/api/test-translation', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text,
          provider: sandboxProvider.value,
          model_name: sandboxModel.value,
          target_lang: envTargetLang.value || 'Indonesian',
        }),
      });
      const data = await res.json();
      sandboxOutputBox.classList.remove('hidden');
      if (data.success) {
        sandboxResultProvider.textContent = data.provider;
        sandboxResultLatency.textContent = `${data.latency_ms} ms`;
        sandboxResultText.textContent = data.translated_text;
      } else {
        sandboxResultText.textContent = 'Gagal: ' + data.error;
      }
    } finally {
      btnRunSandbox.disabled = false;
    }
  });

  btnTestDeepl.addEventListener('click', async () => {
    try {
      const r = await fetch('/api/check-deepl', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ key: envDeeplKey.value.trim() }),
      });
      const data = await r.json();
      renderDeepLDetails(data);
      showToast(data.message, data.status === 'active' ? 'success' : 'error');
    } catch (e) { showToast(e.message, 'error'); }
  });

  btnTestMymemory.addEventListener('click', async () => {
    try {
      const r = await fetch('/api/check-mymemory', { method: 'POST' });
      const data = await r.json();
      renderMyMemoryDetails(data);
      showToast(data.message, data.status === 'active' ? 'success' : 'error');
    } catch (e) { showToast(e.message, 'error'); }
  });

  // Settings form
  envSettingsForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    state.env.model_name = envModelSelect.value;
    state.env.translation_provider = envProviderSelect.value;
    state.env.target_lang = envTargetLang.value.trim();
    state.env.deepl_api_key = envDeeplKey.value.trim();
    studioModelSelect.value = state.env.model_name;
    studioProviderSelect.value = state.env.translation_provider;
    await saveEnvDirect(state.env);
    showToast('Pengaturan disimpan ke .env!', 'success');
  });

  async function saveEnvDirect(envData) {
    const res = await fetch('/api/save-env', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(envData),
    });
    return await res.json();
  }

  btnCheckAll.addEventListener('click', scanAllApis);

  // -------------------------------------------------------------
  // INITIAL STARTUP
  // -------------------------------------------------------------
  loadInitialEnv();
  loadInputFiles();
  loadOutputFiles();
});
