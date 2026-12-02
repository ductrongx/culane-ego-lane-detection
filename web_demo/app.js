const state = {
  videos: [],
  images: [],
  videoIndex: 0,
  imageIndex: 0,
  imageCache: new Map(),
  imageRequest: 0,
  uploadRequest: 0,
  pendingFile: null,
  pendingPayload: null,
  reportImages: [],
  reportEnabled: new Set(),
  reportDirty: false,
};

const $ = (selector) => document.querySelector(selector);

const videoB0 = $('#video-b0');
const videoP = $('#video-p');
const videoSelect = $('#video-select');
const playButton = $('#play-button');
const playLabel = $('#play-label');
const imageSelect = $('#image-select');
const imageB0 = $('#image-b0');
const imageP = $('#image-p');
const imageCounter = $('#image-counter');
const imageMeta = $('#image-meta');
const uploadInput = $('#image-upload');
const uploadDrop = $('#upload-drop');
const uploadStatus = $('#upload-status');
const keepButton = $('#keep-image');
const reportGrid = $('#report-grid');
const reportStats = $('#report-stats');
const reportStatus = $('#report-status');
const reportFile = $('#report-file');
const reportSave = $('#report-save');
const previewModal = $('#preview-modal');
const previewTitle = $('#preview-title');
const previewMeta = $('#preview-meta');
const previewB0 = $('#preview-b0');
const previewP = $('#preview-p');
const toast = $('#toast');

let toastTimer = null;

function showToast(message) {
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 5000);
}

function setEmpty(element, message = '') {
  element.textContent = message;
  element.classList.toggle('hidden', !message);
}

function setServerStatus(text) {
  $('#server-status').textContent = text;
}

function updateImageCountStatus() {
  setServerStatus(`Sẵn sàng · ${state.images.length} ảnh thực tế`);
}

function setPlaying(playing) {
  playButton.classList.toggle('is-playing', playing);
  playLabel.textContent = playing ? 'Tạm dừng' : 'Phát';
}

function setUploadStatus(message, tone = '') {
  uploadStatus.textContent = message;
  uploadStatus.classList.remove('ok', 'busy');
  if (tone) uploadStatus.classList.add(tone);
}

function setKeepEnabled(enabled) {
  keepButton.disabled = !enabled;
}

function clearPending(resetStatus = true) {
  state.uploadRequest += 1;
  state.pendingFile = null;
  state.pendingPayload = null;
  setKeepEnabled(false);
  if (resetStatus) setUploadStatus('Chưa chọn ảnh');
}

function imageOptionLabel(image) {
  return image.source === 'upload' ? `Tải lên · ${image.name}` : image.clip;
}

function renderImageOptions() {
  imageSelect.innerHTML = '';
  state.images.forEach((image, index) => {
    const option = document.createElement('option');
    option.value = String(index);
    option.textContent = imageOptionLabel(image);
    imageSelect.append(option);
  });
}

function setReportStatus(message, tone = '') {
  reportStatus.textContent = message;
  reportStatus.classList.remove('ok', 'busy');
  if (tone) reportStatus.classList.add(tone);
}

function formatPct(value) {
  return `${(value * 100).toFixed(1)}%`;
}

function formatDelta(value) {
  return `${value >= 0 ? '+' : ''}${(value * 100).toFixed(1)} pp`;
}

function sourceLabel(source) {
  if (source === 'upload') return 'Tải lên';
  if (source === 'culane') return 'CULane';
  return 'TuSimple';
}

function reportCard(item) {
  const metrics = item.metrics;
  const metricsHtml = metrics ? [
    `<span class="metric ${metrics.acc5_p >= metrics.acc5_b0 ? 'good' : 'bad'}">P ${formatPct(metrics.acc5_p)}</span>`,
    `<span class="metric">B0 ${formatPct(metrics.acc5_b0)}</span>`,
    `<span class="metric ${metrics.delta >= 0 ? 'good' : 'bad'}">Δ ${formatDelta(metrics.delta)}</span>`,
  ].join('') : '<span class="metric">Chưa có nhãn</span>';
  const enabled = state.reportEnabled.has(item.id);
  return `
    <article class="report-card${enabled ? ' selected' : ''}" data-report-card="${escapeHtml(item.id)}">
      <div class="report-preview">
        <img loading="lazy" src="/api/preview?id=${encodeURIComponent(item.id)}" alt="So sánh B0 và P">
        <span class="report-source">${sourceLabel(item.source)}</span>
      </div>
      <div class="report-preview-labels">
        <span><span class="dot dot-b0"></span>B0 · Baseline</span>
        <span><span class="dot dot-p"></span>P · Đề xuất</span>
      </div>
      <div class="report-info">
        <div class="report-title" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</div>
        <div class="report-sub">${escapeHtml(item.clip)}</div>
        <div class="report-metrics">${metricsHtml}</div>
        <div class="report-actions">
          <label class="report-check">
            <input type="checkbox" data-report-id="${escapeHtml(item.id)}" ${enabled ? 'checked' : ''}>
            Trong options
          </label>
          <button class="mini-button" type="button" data-preview-id="${escapeHtml(item.id)}">Xem lớn</button>
        </div>
      </div>
    </article>`;
}

function updateReportStats() {
  reportStats.textContent = `${state.reportEnabled.size} / ${state.reportImages.length} ảnh sẽ hiện trong Chọn ảnh`;
}

function renderReport() {
  if (!state.reportImages.length) {
    reportGrid.innerHTML = '<div class="meta-bar"><span>Thư viện đang trống. Dùng “Chọn tệp” để thêm ảnh.</span></div>';
    updateReportStats();
    return;
  }
  reportGrid.innerHTML = state.reportImages.map(reportCard).join('');
  updateReportStats();
}

async function loadReport() {
  try {
    const response = await fetch('/api/report');
    if (!response.ok) throw new Error('Không tải được thư viện ảnh.');
    const payload = await response.json();
    state.reportImages = payload.images || [];
    state.reportEnabled = new Set(state.reportImages.filter((item) => item.enabled).map((item) => item.id));
    state.reportDirty = false;
    renderReport();
    setReportStatus('Đã tải thư viện.');
  } catch (error) {
    reportGrid.innerHTML = `<div class="meta-bar"><span>${escapeHtml(error.message)}</span></div>`;
    setReportStatus(error.message);
    showToast(error.message);
  }
}

async function saveReport() {
  reportSave.disabled = true;
  setReportStatus('Đang lưu lựa chọn…', 'busy');
  try {
    const response = await fetch('/api/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: [...state.reportEnabled] }),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || 'Không lưu được lựa chọn.');
    }
    state.reportDirty = false;
    setReportStatus('Đã lưu. Dropdown Chọn ảnh đã cập nhật.', 'ok');
    await refreshDemoImages();
  } catch (error) {
    setReportStatus(error.message);
    showToast(error.message);
  } finally {
    reportSave.disabled = false;
  }
}

async function uploadReportImage(file) {
  if (!file) return;
  if (!file.type.startsWith('image/')) {
    showToast('Chỉ nhận tệp ảnh JPG, PNG hoặc WEBP.');
    return;
  }
  if (file.size > 25 * 1024 * 1024) {
    showToast('Ảnh lớn hơn 25 MB.');
    return;
  }
  setReportStatus(`Đang thêm ${file.name}…`, 'busy');
  try {
    const response = await fetch(`/api/keep?name=${encodeURIComponent(file.name)}`, {
      method: 'POST',
      headers: { 'Content-Type': file.type || 'application/octet-stream' },
      body: file,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || 'Không thêm được ảnh.');
    }
    const { item } = await response.json();
    await loadReport();
    await refreshDemoImages(item.id);
    setReportStatus(`Đã thêm “${item.name}” và bật trong options.`, 'ok');
  } catch (error) {
    setReportStatus(error.message);
    showToast(error.message);
  }
}

async function openPreview(id) {
  const image = state.reportImages.find((item) => item.id === id);
  if (!image) return;
  previewModal.classList.remove('hidden');
  previewModal.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';
  previewTitle.textContent = image.name;
  previewMeta.textContent = `${sourceLabel(image.source)} · ${image.clip}`;
  previewB0.removeAttribute('src');
  previewP.removeAttribute('src');
  try {
    const response = await fetch(`/api/compare?id=${encodeURIComponent(id)}`);
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || 'Không xem được kết quả.');
    }
    const payload = await response.json();
    previewB0.src = payload.baseline;
    previewP.src = payload.proposed;
  } catch (error) {
    showToast(error.message);
  }
}

function closePreview() {
  previewModal.classList.add('hidden');
  previewModal.setAttribute('aria-hidden', 'true');
  document.body.style.overflow = '';
  previewB0.removeAttribute('src');
  previewP.removeAttribute('src');
}

async function refreshDemoImages(preferredId = null) {
  const previousId = preferredId
    || (state.images[state.imageIndex] && state.images[state.imageIndex].id);
  const response = await fetch('/api/demo');
  if (!response.ok) throw new Error('Không tải được danh sách ảnh.');
  const payload = await response.json();
  state.images = payload.images || [];
  renderImageOptions();
  updateImageCountStatus();
  if (!state.images.length) {
    imageSelect.innerHTML = '<option>Không có ảnh trong options</option>';
    imageSelect.disabled = true;
    imageCounter.textContent = '0 / 0';
    imageMeta.innerHTML = '<span>Chưa có ảnh nào được chọn trong Report.</span>';
    setEmpty($('#image-b0-empty'), 'Chưa có ảnh');
    setEmpty($('#image-p-empty'), 'Chưa có ảnh');
    return;
  }
  imageSelect.disabled = false;
  let index = state.images.findIndex((image) => image.id === previousId);
  if (index < 0) index = 0;
  selectImage(index);
}

async function loadDemo() {
  const response = await fetch('/api/demo');
  if (!response.ok) throw new Error('Không tải được danh sách demo.');
  const payload = await response.json();
  state.videos = payload.videos || [];
  state.images = payload.images || [];
  updateImageCountStatus();

  videoSelect.innerHTML = '';
  state.videos.forEach((video, index) => {
    const option = document.createElement('option');
    option.value = String(index);
    option.textContent = video.label;
    videoSelect.append(option);
  });
  if (!state.videos.length) {
    videoSelect.innerHTML = '<option>Không có video</option>';
    videoSelect.disabled = true;
    playButton.disabled = true;
  } else {
    selectVideo(0);
  }

  renderImageOptions();
  if (!state.images.length) {
    imageSelect.innerHTML = '<option>Không có ảnh thực tế</option>';
    imageSelect.disabled = true;
    imageCounter.textContent = '0 / 0';
    imageMeta.innerHTML = '<span>Không tìm thấy ảnh. Dùng ô phía trên để chọn ảnh từ máy.</span>';
  } else {
    selectImage(0);
  }
}

function selectVideo(index) {
  if (!state.videos.length) return;
  state.videoIndex = (index + state.videos.length) % state.videos.length;
  const video = state.videos[state.videoIndex];
  videoSelect.value = String(state.videoIndex);
  pauseVideos();
  [videoB0, videoP].forEach((element) => {
    element.removeAttribute('src');
    element.load();
  });
  setEmpty($('#video-b0-empty'), 'Đang tải video…');
  setEmpty($('#video-p-empty'), 'Đang tải video…');
  videoB0.src = video.baseline;
  videoP.src = video.proposed;
  videoB0.load();
  videoP.load();
}

function pauseVideos() {
  if (!videoB0.paused) videoB0.pause();
  if (!videoP.paused) videoP.pause();
  setPlaying(false);
}

async function togglePlay() {
  if (!state.videos.length) return;
  if (!videoB0.paused || !videoP.paused) {
    pauseVideos();
    return;
  }
  try {
    await Promise.all([videoB0.play(), videoP.play()]);
  } catch (error) {
    showToast('Không phát được video. Kiểm tra assets hoặc chạy scripts/make_web_demo_assets.py.');
  }
}

function bindVideo(element, emptyElement) {
  element.addEventListener('loadeddata', () => {
    setEmpty(emptyElement, '');
  });
  element.addEventListener('error', () => {
    setEmpty(emptyElement, 'Không tải được video. Chạy scripts/make_web_demo_assets.py.');
    setPlaying(false);
  });
  element.addEventListener('play', () => {
    setPlaying(true);
    const other = element === videoB0 ? videoP : videoB0;
    if (other.paused && other.readyState >= 2) {
      other.play().catch(() => {});
    }
  });
  element.addEventListener('pause', () => {
    const other = element === videoB0 ? videoP : videoB0;
    if (!other.paused) other.pause();
    setPlaying(!videoB0.paused || !videoP.paused);
  });
}

function keepVideosInSync() {
  if (videoB0.paused || videoP.paused) return;
  if (Math.abs(videoB0.currentTime - videoP.currentTime) > 0.18) {
    videoP.currentTime = videoB0.currentTime;
  }
}

function selectImage(index) {
  if (!state.images.length) return;
  clearPending();
  state.imageIndex = (index + state.images.length) % state.images.length;
  imageSelect.value = String(state.imageIndex);
  loadImage(state.images[state.imageIndex]);
}

function sourceName(source) {
  if (source === 'upload') return 'Tải lên';
  if (source === 'culane') return 'CULane';
  return 'TuSimple';
}

function sourceLabel(source) {
  return sourceName(source);
}

async function loadImage(image) {
  const requestId = ++state.imageRequest;
  imageCounter.textContent = `${state.imageIndex + 1} / ${state.images.length}`;
  imageMeta.innerHTML = `<span class="meta-item"><span class="meta-key">Đang xử lý</span><strong>${escapeHtml(imageOptionLabel(image))}</strong></span>`;
  setEmpty($('#image-b0-empty'), 'Đang chạy B0…');
  setEmpty($('#image-p-empty'), 'Đang chạy P…');

  try {
    let payload = state.imageCache.get(image.id);
    if (!payload) {
      const response = await fetch(`/api/compare?id=${encodeURIComponent(image.id)}`);
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || 'Không xử lý được ảnh.');
      }
      payload = await response.json();
      state.imageCache.set(image.id, payload);
    }
    if (requestId !== state.imageRequest) return;
    imageB0.src = payload.baseline;
    imageP.src = payload.proposed;
    setEmpty($('#image-b0-empty'), '');
    setEmpty($('#image-p-empty'), '');
    imageMeta.innerHTML = [
      `<span class="meta-item"><span class="meta-key">Ảnh</span><strong>${escapeHtml(payload.name)}</strong></span>`,
      `<span class="meta-item"><span class="meta-key">Nguồn</span><strong>${sourceLabel(payload.source)}</strong></span>`,
      `<span class="meta-item"><span class="meta-key">Kích thước hiển thị</span><strong>${payload.width}×${payload.height}</strong></span>`,
    ].join('');
  } catch (error) {
    if (requestId !== state.imageRequest) return;
    setEmpty($('#image-b0-empty'), 'Không có kết quả');
    setEmpty($('#image-p-empty'), 'Không có kết quả');
    imageMeta.innerHTML = `<span>${escapeHtml(error.message)}</span>`;
    showToast(error.message);
  }
}

async function compareUpload(file) {
  if (!file) return;
  if (!file.type.startsWith('image/')) {
    showToast('Chỉ nhận tệp ảnh JPG, PNG hoặc WEBP.');
    return;
  }
  if (file.size > 25 * 1024 * 1024) {
    showToast('Ảnh lớn hơn 25 MB.');
    return;
  }

  clearPending(false);
  const requestId = ++state.uploadRequest;
  state.imageRequest += 1;
  state.pendingFile = file;
  state.pendingPayload = null;
  setKeepEnabled(false);
  setUploadStatus(`Đang chạy B0 và P trên ${file.name}…`, 'busy');
  imageCounter.textContent = 'Ảnh thử';
  imageMeta.innerHTML = `<span class="meta-item"><span class="meta-key">Ảnh đang thử</span><strong>${escapeHtml(file.name)}</strong></span>`;
  setEmpty($('#image-b0-empty'), 'Đang chạy B0…');
  setEmpty($('#image-p-empty'), 'Đang chạy P…');

  try {
    const response = await fetch(`/api/compare-upload?name=${encodeURIComponent(file.name)}`, {
      method: 'POST',
      headers: { 'Content-Type': file.type || 'application/octet-stream' },
      body: file,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || 'Không xử lý được ảnh.');
    }
    const payload = await response.json();
    if (requestId !== state.uploadRequest) return;
    state.pendingPayload = payload;
    imageB0.src = payload.baseline;
    imageP.src = payload.proposed;
    setEmpty($('#image-b0-empty'), '');
    setEmpty($('#image-p-empty'), '');
    imageMeta.innerHTML = [
      `<span class="meta-item"><span class="meta-key">Ảnh đang thử</span><strong>${escapeHtml(file.name)}</strong></span>`,
      `<span class="meta-item"><span class="meta-key">Kích thước hiển thị</span><strong>${payload.width}×${payload.height}</strong></span>`,
      '<span class="meta-item"><span class="meta-key">Trạng thái</span><strong>Chưa lưu vào danh sách</strong></span>',
    ].join('');
    setUploadStatus('Đã chạy xong. Kiểm tra hai kết quả rồi bấm “Thêm vào danh sách ảnh thực tế”.', 'ok');
    setKeepEnabled(true);
  } catch (error) {
    if (requestId !== state.uploadRequest) return;
    setEmpty($('#image-b0-empty'), 'Không có kết quả');
    setEmpty($('#image-p-empty'), 'Không có kết quả');
    setUploadStatus(error.message);
    showToast(error.message);
  }
}

async function keepPendingImage() {
  if (!state.pendingFile || !state.pendingPayload) return;
  const file = state.pendingFile;
  const payload = state.pendingPayload;
  const requestId = ++state.uploadRequest;
  setKeepEnabled(false);
  setUploadStatus(`Đang lưu ${file.name} vào danh sách…`, 'busy');

  try {
    const response = await fetch(`/api/keep?name=${encodeURIComponent(file.name)}`, {
      method: 'POST',
      headers: { 'Content-Type': file.type || 'application/octet-stream' },
      body: file,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || 'Không lưu được ảnh.');
    }
    const { item } = await response.json();
    if (requestId !== state.uploadRequest) return;
    state.imageCache.set(item.id, {
      ...payload,
      id: item.id,
      name: item.name,
      clip: item.clip,
      source: item.source,
      pending: false,
    });
    state.images.unshift(item);
    state.pendingFile = null;
    state.pendingPayload = null;
    renderImageOptions();
    imageSelect.value = '0';
    state.imageIndex = 0;
    loadImage(item);
    updateImageCountStatus();
    setUploadStatus(`Đã thêm “${item.name}” vào danh sách ảnh thực tế.`, 'ok');
    setKeepEnabled(false);
  } catch (error) {
    if (requestId !== state.uploadRequest) return;
    setKeepEnabled(true);
    setUploadStatus(error.message);
    showToast(error.message);
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function setActiveNav(section) {
  const report = section === 'report';
  $('#nav-demo').classList.toggle('active', !report);
  $('#nav-report').classList.toggle('active', report);
  if (report) {
    $('#nav-demo').removeAttribute('aria-current');
    $('#nav-report').setAttribute('aria-current', 'page');
  } else {
    $('#nav-report').removeAttribute('aria-current');
    $('#nav-demo').setAttribute('aria-current', 'page');
  }
}

function activateTab(name) {
  const report = name === 'report';
  const video = name === 'video';
  $('#tab-video').classList.toggle('active', video);
  $('#tab-image').classList.toggle('active', !video && !report);
  $('#tab-video').setAttribute('aria-selected', String(video));
  $('#tab-image').setAttribute('aria-selected', String(!video && !report));
  $('.tabs').classList.toggle('hidden', report);
  $('#video-panel').classList.toggle('hidden', !video);
  $('#image-panel').classList.toggle('hidden', video || report);
  $('#report-panel').classList.toggle('hidden', !report);
  setActiveNav(report ? 'report' : 'demo');
  if (!video) pauseVideos();
  if (report) loadReport();
}

function bindUpload() {
  uploadInput.addEventListener('change', () => {
    const file = uploadInput.files && uploadInput.files[0];
    uploadInput.value = '';
    if (file) compareUpload(file);
  });
  ['dragenter', 'dragover'].forEach((eventName) => {
    uploadDrop.addEventListener(eventName, (event) => {
      event.preventDefault();
      uploadDrop.classList.add('dragging');
    });
  });
  ['dragleave', 'drop'].forEach((eventName) => {
    uploadDrop.addEventListener(eventName, (event) => {
      event.preventDefault();
      uploadDrop.classList.remove('dragging');
    });
  });
  uploadDrop.addEventListener('drop', (event) => {
    const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
    if (file) compareUpload(file);
  });
  keepButton.addEventListener('click', keepPendingImage);
}

function bindReport() {
  reportGrid.addEventListener('change', (event) => {
    const checkbox = event.target.closest('input[data-report-id]');
    if (!checkbox) return;
    const card = checkbox.closest('.report-card');
    if (checkbox.checked) state.reportEnabled.add(checkbox.dataset.reportId);
    else state.reportEnabled.delete(checkbox.dataset.reportId);
    if (card) card.classList.toggle('selected', checkbox.checked);
    state.reportDirty = true;
    updateReportStats();
    setReportStatus('Có thay đổi chưa lưu. Bấm “Lưu lựa chọn”.', 'busy');
  });
  reportGrid.addEventListener('click', (event) => {
    const button = event.target.closest('[data-preview-id]');
    if (button) openPreview(button.dataset.previewId);
  });
  reportFile.addEventListener('change', () => {
    const file = reportFile.files && reportFile.files[0];
    reportFile.value = '';
    if (file) uploadReportImage(file);
  });
  reportSave.addEventListener('click', saveReport);
  $('#report-select-all').addEventListener('click', () => {
    state.reportEnabled = new Set(state.reportImages.map((item) => item.id));
    state.reportDirty = true;
    renderReport();
    setReportStatus('Đã chọn tất cả. Bấm “Lưu lựa chọn”.', 'busy');
  });
  $('#report-clear').addEventListener('click', () => {
    state.reportEnabled = new Set();
    state.reportDirty = true;
    renderReport();
    setReportStatus('Đã bỏ chọn tất cả. Bấm “Lưu lựa chọn”.', 'busy');
  });
  $('#preview-close').addEventListener('click', closePreview);
  document.querySelector('[data-close-modal]').addEventListener('click', closePreview);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !previewModal.classList.contains('hidden')) closePreview();
  });
}

function bindEvents() {
  videoSelect.addEventListener('change', () => selectVideo(Number(videoSelect.value)));
  playButton.addEventListener('click', togglePlay);
  imageSelect.addEventListener('change', () => selectImage(Number(imageSelect.value)));
  $('#prev-image').addEventListener('click', () => selectImage(state.imageIndex - 1));
  $('#next-image').addEventListener('click', () => selectImage(state.imageIndex + 1));
  $('#tab-video').addEventListener('click', () => activateTab('video'));
  $('#tab-image').addEventListener('click', () => activateTab('image'));
  $('#nav-demo').addEventListener('click', () => activateTab('video'));
  $('#nav-report').addEventListener('click', () => activateTab('report'));
  document.querySelectorAll('.nav-item[href="#video-panel"], .nav-item[href="#image-panel"]').forEach((link) => {
    link.addEventListener('click', () => activateTab(link.getAttribute('href') === '#video-panel' ? 'video' : 'image'));
  });
  bindVideo(videoB0, $('#video-b0-empty'));
  bindVideo(videoP, $('#video-p-empty'));
  bindUpload();
  bindReport();
  setInterval(keepVideosInSync, 500);
}

bindEvents();
loadDemo().catch((error) => {
  setServerStatus('Lỗi kết nối');
  showToast(error.message);
});
