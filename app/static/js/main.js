// StudentFace — Frontend Controller

let currentFile = null;
let currentPreviewUrl = null;
let allStudents = [];
let activeFilter = 'all';

const RING_CIRCUMFERENCE = 2 * Math.PI * 64; // 402.12

// ============================================================
// Initialization
// ============================================================

document.addEventListener('DOMContentLoaded', () => {
  initSplashLoader();
  initNavigation();
  initUpload();
  initStudentDirectory();
  initTracker();
  refreshStudents();
  refreshTrainStatus();
  refreshDispenserStatus();
  setInterval(refreshDispenserStatus, 10000);
});

function initSplashLoader() {
  const loader = document.getElementById('app-loader');
  if (!loader) return;
  setTimeout(() => {
    loader.classList.add('fade-out');
    setTimeout(() => loader.remove(), 420);
  }, 750);
}

// ============================================================
// Tab Navigation
// ============================================================

function switchTab(tabName) {
  document.querySelectorAll('.tab-panel').forEach((panel) => {
    const isTarget = panel.dataset.tab === tabName;
    panel.hidden = !isTarget;
    panel.classList.toggle('active', isTarget);
  });

  document.querySelectorAll('.bottom-nav .nav-tab').forEach((btn) => {
    const isTarget = btn.dataset.nav === tabName;
    btn.classList.toggle('active', isTarget);
    if (isTarget) {
      btn.setAttribute('aria-current', 'page');
    } else {
      btn.removeAttribute('aria-current');
    }
  });

  if (tabName === 'students') {
    refreshStudents();
  } else if (tabName === 'tracker') {
    refreshTrainStatus();
  }
}

function initNavigation() {
  document.querySelectorAll('[data-nav]').forEach((el) => {
    el.addEventListener('click', () => {
      switchTab(el.dataset.nav);
    });
  });

  const focusUpload = () => {
    switchTab('home');
    const uploadCard = document.getElementById('upload-card');
    uploadCard?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };

  document.getElementById('hero-scan-btn')?.addEventListener('click', focusUpload);
  document.querySelector('[data-action="focus-upload"]')?.addEventListener('click', focusUpload);

  document.getElementById('status-bell-btn')?.addEventListener('click', () => {
    switchTab('tracker');
  });
}

// ============================================================
// Photo Upload & Face Detection (POST /upload)
// ============================================================

function initUpload() {
  const dropZone = document.getElementById('drop-zone');
  const photoInput = document.getElementById('photo-input');
  const dropZoneContent = document.getElementById('drop-zone-content');
  const previewCard = document.getElementById('file-preview-card');
  const previewImage = document.getElementById('preview-image');
  const previewFilename = document.getElementById('preview-filename');
  const removeFileBtn = document.getElementById('remove-file-btn');
  const submitBtn = document.getElementById('submit-btn');
  const uploadForm = document.getElementById('upload-form');
  const formError = document.getElementById('form-error');
  const newUploadBtn = document.getElementById('new-upload-btn');
  const downloadBtn = document.getElementById('download-btn');

  const btnText = submitBtn?.querySelector('.btn-text');
  const btnLoading = submitBtn?.querySelector('.btn-loading');

  function setSelectedFile(file) {
    if (!file) return;
    const validTypes = ['image/png', 'image/jpeg', 'image/gif', 'image/webp'];
    if (!validTypes.includes(file.type)) {
      showToast('Invalid file type. Use PNG, JPG, GIF, or WebP.', 'error');
      return;
    }
    if (file.size > 16 * 1024 * 1024) {
      showToast('File too large. Maximum 16MB.', 'error');
      return;
    }

    if (currentPreviewUrl) URL.revokeObjectURL(currentPreviewUrl);
    currentFile = file;
    currentPreviewUrl = URL.createObjectURL(file);

    previewImage.src = currentPreviewUrl;
    previewImage.alt = 'Preview of ' + file.name;
    previewFilename.textContent = file.name;

    dropZoneContent.hidden = true;
    previewCard.hidden = false;
    dropZone.classList.add('has-file');
    submitBtn.disabled = false;
    formError.hidden = true;
  }

  function clearSelectedFile() {
    if (currentPreviewUrl) URL.revokeObjectURL(currentPreviewUrl);
    currentFile = null;
    currentPreviewUrl = null;
    photoInput.value = '';

    dropZoneContent.hidden = false;
    previewCard.hidden = true;
    dropZone.classList.remove('has-file');
    submitBtn.disabled = true;
  }

  dropZone.addEventListener('click', (e) => {
    if (e.target.closest('#remove-file-btn') || e.target.closest('label.browse-link')) return;
    photoInput.click();
  });

  dropZone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      photoInput.click();
    }
  });

  photoInput.addEventListener('change', (e) => {
    setSelectedFile(e.target.files[0]);
  });

  removeFileBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    clearSelectedFile();
  });

  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
  });

  dropZone.addEventListener('dragleave', (e) => {
    e.preventDefault();
    if (!dropZone.contains(e.relatedTarget)) {
      dropZone.classList.remove('drag-over');
    }
  });

  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file) setSelectedFile(file);
  });

  uploadForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!currentFile) {
      showToast('Please select a photo first.', 'warning');
      return;
    }

    submitBtn.disabled = true;
    formError.hidden = true;
    if (btnText) btnText.hidden = true;
    if (btnLoading) btnLoading.hidden = false;

    try {
      const formData = new FormData();
      formData.append('photo', currentFile);

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 30000);
      const response = await fetch('/upload', {
        method: 'POST',
        body: formData,
        headers: { Accept: 'application/json' },
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      const data = await parseJsonResponse(response);

      if (!response.ok || !data.success) {
        throw new Error(data.error || 'Detection failed');
      }

      renderResults(data.result, currentPreviewUrl, data.image_data_url, data.pay_later_txn, data.stock_empty);
      if (data.dispenser_triggered) {
        showToast('Verified! Pay-Later recorded — Dispensing pad now.', 'success');
      } else if (data.stock_empty && (data.result?.recognized_students || []).some((s) => s.student_id)) {
        showToast('Dispenser is EMPTY! Cannot dispense right now.', 'warning');
      } else {
        showToast(`Detected ${data.result.faces_detected || 0} face(s)`, 'info');
      }
    } catch (err) {
      formError.hidden = false;
      formError.textContent = err.message;
      showToast(err.message, 'error');
    } finally {
      submitBtn.disabled = !currentFile;
      if (btnText) btnText.hidden = false;
      if (btnLoading) btnLoading.hidden = true;
    }
  });

  newUploadBtn?.addEventListener('click', () => {
    document.getElementById('results-section').hidden = true;
    clearSelectedFile();
    document.getElementById('upload-card')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });

  downloadBtn?.addEventListener('click', () => {
    const downloadUrl = window.currentResults?.imageDataUrl;
    if (!downloadUrl) {
      showToast('No processed image available.', 'warning');
      return;
    }
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = `studentface-${Date.now()}.jpg`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    showToast('Download started', 'success');
  });
}

function renderResults(result, originalImageUrl, imageDataUrl, payLaterTxn, stockEmpty) {
  const resultsSection = document.getElementById('results-section');
  const processedImage = document.getElementById('processed-image');
  const grid = document.getElementById('student-results-grid');
  const summaryTitle = document.getElementById('results-summary-title');
  const summarySub = document.getElementById('results-summary-sub');

  const displayImageUrl = imageDataUrl || originalImageUrl;
  window.currentResults = { result, originalImageUrl, imageDataUrl: displayImageUrl };

  processedImage.src = displayImageUrl;

  const facesCount = result.faces_detected || 0;
  const hasVerified = (result.recognized_students || []).some((s) => Boolean(s.student_id));
  summaryTitle.textContent = payLaterTxn
    ? 'Verified — Dispensing Pad!'
    : (hasVerified && stockEmpty ? 'Verified — Dispenser Empty' : (facesCount > 0 ? 'Verification Complete' : 'No Faces Found'));
  summarySub.textContent = result.error
    ? result.error
    : (payLaterTxn
        ? `Pay Later recorded (₹${payLaterTxn.amount} due) • Machine triggered`
        : (hasVerified && stockEmpty
            ? 'Pads are out of stock — dispense blocked until refilled'
            : `${facesCount} face${facesCount === 1 ? '' : 's'} analyzed in photo`));

  grid.innerHTML = '';

  if (result.recognized_students && result.recognized_students.length > 0) {
    result.recognized_students.forEach((student) => {
      const confidence = student.confidence || 0;
      let confidenceClass = 'low';
      let confidenceLabel = 'Low';
      if (confidence >= 80) {
        confidenceClass = 'high';
        confidenceLabel = 'High';
      } else if (confidence >= 50) {
        confidenceClass = 'medium';
        confidenceLabel = 'Medium';
      }

      const isRecognized = Boolean(student.student_id);
      const displayName = !isRecognized ? 'Unregistered User' : (student.name || 'Unknown');

      const card = document.createElement('div');
      card.className = `student-card-result ${isRecognized ? 'known' : 'unknown'}`;
      card.setAttribute('role', 'listitem');
      card.innerHTML = `
        <div class="student-result-name">${escapeHtml(displayName)}</div>
        <div class="student-result-meta">
          <span class="confidence-badge ${confidenceClass}">${confidenceLabel}: ${confidence}%</span>
          <span class="status-pill ${isRecognized ? 'recognized' : 'unknown'}">
            ${isRecognized ? 'VERIFIED' : 'UNVERIFIED'}
          </span>
          ${isRecognized ? `<span class="student-id-badge">ID: ${escapeHtml(student.student_id)}</span>` : ''}
        </div>
      `;
      grid.appendChild(card);
    });
  } else {
    grid.innerHTML = `
      <div class="student-results-empty" role="status">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <circle cx="11" cy="11" r="8"/>
          <line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <p>No faces detected. Try a clearer, well-lit photo.</p>
      </div>
    `;
  }

  resultsSection.hidden = false;

  const autoScroll = document.getElementById('toggle-autoscroll')?.checked ?? true;
  if (autoScroll) {
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}

// ============================================================
// Student Directory (GET / POST / DELETE /api/students)
// ============================================================

function initStudentDirectory() {
  const modal = document.getElementById('add-student-modal');
  const openBtns = [
    document.getElementById('open-add-student-btn'),
    document.getElementById('banner-add-student-btn'),
  ];
  const closeBtn = document.getElementById('close-modal-btn');
  const addForm = document.getElementById('add-student-form');

  openBtns.forEach((btn) => {
    btn?.addEventListener('click', () => {
      modal.hidden = false;
    });
  });

  closeBtn?.addEventListener('click', () => {
    modal.hidden = true;
  });

  modal?.addEventListener('click', (e) => {
    if (e.target === modal) modal.hidden = true;
  });

  document.querySelectorAll('.filter-pill').forEach((pill) => {
    pill.addEventListener('click', () => {
      document.querySelectorAll('.filter-pill').forEach((p) => p.classList.remove('active'));
      pill.classList.add('active');
      activeFilter = pill.dataset.filter;
      renderStudentsGrid();
    });
  });

  addForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const saveBtn = document.getElementById('save-student-btn');
    saveBtn.disabled = true;
    saveBtn.textContent = 'Saving...';

    try {
      const formData = new FormData(addForm);
      const response = await fetch('/api/students', {
        method: 'POST',
        body: formData,
        headers: { Accept: 'application/json' },
      });
      const data = await parseJsonResponse(response);

      if (!response.ok || !data.success) {
        throw new Error(data.error || 'Failed to add student');
      }

      showToast(`Added ${data.student.name}`, 'success');
      addForm.reset();
      modal.hidden = true;
      await refreshStudents();
      await refreshTrainStatus();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = 'Save Student';
    }
  });
}

async function refreshStudents() {
  try {
    const response = await fetch('/api/students');
    const data = await response.json();
    allStudents = data.students || [];

    renderStudentsGrid();
  } catch (err) {
    console.error('Failed to load students:', err);
  }
}

function renderStudentsGrid() {
  const grid = document.getElementById('students-grid');
  if (!grid) return;

  const filtered = allStudents.filter((s) => {
    if (activeFilter === 'with-photo') return Boolean(s.photo_path);
    if (activeFilter === 'no-photo') return !s.photo_path;
    return true;
  });

  if (filtered.length === 0) {
    grid.innerHTML = `
      <div class="empty-state-box">
        No students found in this view. Tap <strong>+ Add</strong> to enroll a student.
      </div>
    `;
    return;
  }

  grid.innerHTML = '';
  filtered.forEach((student) => {
    const card = document.createElement('div');
    card.className = 'student-grid-card';

    const initials = (student.name || '?')
      .split(' ')
      .map((w) => w[0])
      .join('')
      .slice(0, 2)
      .toUpperCase();

    const photoUrl = student.photo_path
      ? student.photo_path.replace(/^.*[\/\\]static/, '/static')
      : null;

    const avatarHtml = photoUrl
      ? `<img class="student-avatar" src="${escapeHtml(photoUrl)}" alt="${escapeHtml(student.name)}">`
      : `<div class="student-avatar">${escapeHtml(initials)}</div>`;

    card.innerHTML = `
      ${avatarHtml}
      <div class="student-card-name">${escapeHtml(student.name)}</div>
      <div class="student-card-id">ID: ${escapeHtml(student.id)}</div>
      <button type="button" class="student-delete-btn" data-delete-id="${escapeHtml(student.id)}">Remove</button>
    `;

    card.querySelector('[data-delete-id]')?.addEventListener('click', () => {
      deleteStudent(student.id, student.name);
    });

    grid.appendChild(card);
  });
}

async function deleteStudent(studentId, studentName) {
  try {
    const response = await fetch(`/api/students/${encodeURIComponent(studentId)}`, {
      method: 'DELETE',
      headers: { Accept: 'application/json' },
    });
    const data = await parseJsonResponse(response);
    if (!response.ok || !data.success) {
      throw new Error(data.error || 'Failed to remove student');
    }
    showToast(`Removed ${studentName}`, 'success');
    await refreshStudents();
    await refreshTrainStatus();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

// ============================================================
// Model Tracker & Training (GET /api/train/status, POST /api/train)
// ============================================================

function initTracker() {
  const retrainBtn = document.getElementById('retrain-model-btn');
  const btnText = retrainBtn?.querySelector('.btn-text');
  const btnLoading = retrainBtn?.querySelector('.btn-loading');

  retrainBtn?.addEventListener('click', async () => {
    retrainBtn.disabled = true;
    if (btnText) btnText.hidden = true;
    if (btnLoading) btnLoading.hidden = false;

    try {
      const response = await fetch('/api/train', {
        method: 'POST',
        headers: { Accept: 'application/json' },
      });
      const data = await parseJsonResponse(response);
      if (!response.ok || !data.success) {
        throw new Error(data.error || 'Training failed');
      }
      showToast(data.message || 'Model trained!', 'success');
      await refreshTrainStatus();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      retrainBtn.disabled = false;
      if (btnText) btnText.hidden = false;
      if (btnLoading) btnLoading.hidden = true;
    }
  });
}

async function refreshTrainStatus() {
  try {
    const response = await fetch('/api/train/status');
    const data = await response.json();

    const trained = data.students_in_model || 0;
    const total = data.total_students || 0;
    const isTrained = Boolean(data.model_trained);

    const ringFill = document.getElementById('training-ring-fill');
    const ratio = total > 0 ? Math.min(trained / total, 1) : (isTrained ? 1 : 0);
    if (ringFill) {
      ringFill.style.strokeDashoffset = RING_CIRCUMFERENCE * (1 - ratio);
    }

    const ringCountEl = document.getElementById('ring-count-value');
    if (ringCountEl) ringCountEl.textContent = `${trained} / ${total}`;

    const statusPill = document.getElementById('tracker-status-pill');
    if (statusPill) statusPill.textContent = isTrained ? 'Ready' : 'Needs Training';

    const readinessText = document.getElementById('readiness-text');
    if (readinessText) {
      readinessText.textContent = isTrained
        ? `Trained (${trained} face${trained === 1 ? '' : 's'})`
        : 'Not Trained';
    }

    const statusDot = document.getElementById('model-status-dot');
    if (statusDot) statusDot.classList.toggle('ready', isTrained);

    const stepEnrolled = document.getElementById('step-enrolled');
    const stepEnrolledSub = document.getElementById('step-enrolled-sub');
    const stepTrained = document.getElementById('step-trained');
    const stepTrainedSub = document.getElementById('step-trained-sub');
    const stepReady = document.getElementById('step-ready');

    if (stepEnrolled && stepEnrolledSub) {
      stepEnrolled.classList.toggle('done', total > 0);
      stepEnrolledSub.textContent = total > 0
        ? `${total} student${total === 1 ? '' : 's'} in roster`
        : 'Add students on Students tab';
    }

    if (stepTrained && stepTrainedSub) {
      stepTrained.classList.toggle('done', isTrained);
      stepTrained.querySelector('.step-marker').textContent = isTrained ? '✓' : '2';
      stepTrainedSub.textContent = isTrained
        ? `${trained} student${trained === 1 ? '' : 's'} active in model`
        : 'Tap Train / Retrain Model above';
    }

    if (stepReady) {
      stepReady.classList.toggle('done', isTrained);
      stepReady.querySelector('.step-marker').textContent = isTrained ? '✓' : '3';
    }
  } catch (err) {
    console.error('Failed to load train status:', err);
  }
}

// ============================================================
// Utilities
// ============================================================

async function parseJsonResponse(response) {
  const raw = await response.text();
  if (!raw) {
    return { success: false, error: `Empty response (HTTP ${response.status})` };
  }
  try {
    return JSON.parse(raw);
  } catch {
    return {
      success: false,
      error: `Server returned an unexpected response (HTTP ${response.status}). Please try again.`,
    };
  }
}

function showToast(message, type = 'info', duration = 3800) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.setAttribute('role', 'alert');
  toast.textContent = message;
  container.appendChild(toast);

  setTimeout(() => {
    toast.remove();
  }, duration);
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = String(text ?? '');
  return div.innerHTML;
}

async function refreshDispenserStatus() {
  try {
    const res = await fetch('/api/dispenser/status');
    const data = await res.json();
    const machineEl = document.getElementById('chip-esp32-status');
    const stockEl = document.getElementById('chip-stock-status');

    if (machineEl) {
      machineEl.textContent = data.esp32_online ? 'Online' : 'Standby';
      machineEl.classList.toggle('online', Boolean(data.esp32_online));
    }
    if (stockEl && data.stock) {
      const available = data.stock.pads_available !== false;
      stockEl.textContent = available ? 'In Stock' : 'Empty (Alert)';
      stockEl.classList.toggle('online', available);
      stockEl.classList.toggle('empty', !available);
    }
  } catch (err) {
    console.error('Failed to fetch dispenser status:', err);
  }
}
