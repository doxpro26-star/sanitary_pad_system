// Secret Face Studio — Haar Cascade Collector & LBPH Trainer

let capturedBlobs = [];
let cameraStream = null;

document.addEventListener('DOMContentLoaded', () => {
  initCameraControls();
  initForm();
  loadStatusAndStudents();
});

function initCameraControls() {
  const video = document.getElementById('studio-video');
  const placeholder = document.getElementById('cam-placeholder');
  const startCamBtn = document.getElementById('start-cam-btn');
  const autoCollectBtn = document.getElementById('auto-collect-btn');
  const fileInput = document.getElementById('sec-files');
  const clearBtn = document.getElementById('clear-samples-btn');

  startCamBtn.addEventListener('click', async () => {
    if (cameraStream) {
      stopCamera();
      return;
    }
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      video.srcObject = cameraStream;
      video.hidden = false;
      placeholder.hidden = true;
      startCamBtn.textContent = 'Stop Camera';
      autoCollectBtn.disabled = false;
    } catch (err) {
      showToast('Camera access denied or unavailable.', 'error');
    }
  });

  function stopCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach((t) => t.stop());
      cameraStream = null;
    }
    video.srcObject = null;
    video.hidden = true;
    placeholder.hidden = false;
    startCamBtn.textContent = 'Start Camera';
    autoCollectBtn.disabled = true;
  }

  autoCollectBtn.addEventListener('click', async () => {
    if (!cameraStream) return;
    autoCollectBtn.disabled = true;
    autoCollectBtn.textContent = 'Collecting...';

    const canvas = document.createElement('canvas');
    for (let i = 0; i < 10; i++) {
      if (!cameraStream) break;
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);

      const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9));
      if (blob) {
        capturedBlobs.push({ blob, name: `cam_${Date.now()}_${i}.jpg` });
        renderThumbnails();
      }
      await new Promise((r) => setTimeout(r, 300));
    }

    autoCollectBtn.disabled = false;
    autoCollectBtn.textContent = 'Auto-Collect 10';
    showToast(`Captured ${capturedBlobs.length} shot(s)!`, 'success');
  });

  fileInput.addEventListener('change', (e) => {
    const files = Array.from(e.target.files || []);
    files.forEach((f) => capturedBlobs.push({ blob: f, name: f.name }));
    renderThumbnails();
  });

  clearBtn.addEventListener('click', () => {
    capturedBlobs = [];
    fileInput.value = '';
    renderThumbnails();
  });
}

function renderThumbnails() {
  const container = document.getElementById('sample-thumbs');
  const tag = document.getElementById('samples-count-tag');
  tag.textContent = `${capturedBlobs.length} shot${capturedBlobs.length === 1 ? '' : 's'}`;

  container.innerHTML = '';
  if (capturedBlobs.length === 0) {
    container.hidden = true;
    return;
  }
  container.hidden = false;
  capturedBlobs.slice(0, 15).forEach((item) => {
    const img = document.createElement('img');
    img.src = URL.createObjectURL(item.blob);
    img.alt = item.name;
    container.appendChild(img);
  });
}

function initForm() {
  const form = document.getElementById('secret-collect-form');
  const submitBtn = document.getElementById('train-submit-btn');
  const retrainBtn = document.getElementById('retrain-all-btn');

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (capturedBlobs.length === 0) {
      showToast('Capture or upload at least 1 photo first.', 'warning');
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = 'Training...';

    try {
      const formData = new FormData();
      formData.append('name', document.getElementById('sec-name').value.trim());
      formData.append('student_id', document.getElementById('sec-id').value.trim());
      capturedBlobs.forEach((item) => {
        formData.append('photos', item.blob, item.name);
      });

      const res = await fetch('/api/secret/collect-train', {
        method: 'POST',
        body: formData,
        headers: { Accept: 'application/json' },
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        throw new Error(data.error || 'Collection/training failed');
      }

      showToast(data.message, 'success');
      capturedBlobs = [];
      form.reset();
      renderThumbnails();
      await loadStatusAndStudents();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Collect & Train';
    }
  });

  retrainBtn.addEventListener('click', async () => {
    retrainBtn.disabled = true;
    try {
      const res = await fetch('/api/train', { method: 'POST', headers: { Accept: 'application/json' } });
      const data = await res.json();
      if (!res.ok || !data.success) throw new Error(data.error || 'Retrain failed');
      showToast(data.message, 'success');
      await loadStatusAndStudents();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      retrainBtn.disabled = false;
    }
  });
}

async function loadStatusAndStudents() {
  try {
    const res = await fetch('/api/train/status');
    const data = await res.json();
    document.getElementById('studio-model-count').textContent =
      `${data.students_in_model || 0} Trained`;

    const list = document.getElementById('studio-students-list');
    const students = data.students || [];
    if (students.length === 0) {
      list.innerHTML = '<p class="drop-zone-hint">No students enrolled yet.</p>';
      return;
    }

    list.innerHTML = '';
    students.forEach((s) => {
      const row = document.createElement('div');
      row.className = 'student-mini-row';
      row.innerHTML = `
        <div><strong>${escapeHtml(s.name)}</strong> <span style="color:var(--text-muted)">(${escapeHtml(s.id)})</span></div>
        <button type="button" class="mini-del-btn">Delete</button>
      `;
      row.querySelector('.mini-del-btn').addEventListener('click', async () => {
        await fetch(`/api/students/${encodeURIComponent(s.id)}`, { method: 'DELETE' });
        showToast(`Deleted ${s.name}`, 'success');
        await loadStatusAndStudents();
      });
      list.appendChild(row);
    });
  } catch (err) {
    console.error(err);
  }
}

function showToast(message, type = 'info', duration = 3800) {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), duration);
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = String(text ?? '');
  return div.innerHTML;
}
