// Student Face Detection - Simple, Bulletproof JavaScript

let currentFile = null;
let currentPreviewUrl = null;

// ========================================
// File Upload Handling
// ========================================

const dropZone = document.getElementById('drop-zone');
const photoInput = document.getElementById('photo-input');
const previewCard = document.getElementById('file-preview-card');
const previewImage = document.getElementById('preview-image');
const previewFilename = document.getElementById('preview-filename');
const removeFileBtn = document.getElementById('remove-file-btn');
const submitBtn = document.getElementById('submit-btn');
const btnText = submitBtn?.querySelector('.btn-text');
const btnLoading = submitBtn?.querySelector('.btn-loading');
const dropZoneContent = document.getElementById('drop-zone-content');
const formError = document.getElementById('form-error');

// Click drop zone to open file dialog
dropZone.addEventListener('click', (e) => {
  if (e.target === dropZone || e.target.closest('.drop-zone-content')) {
    photoInput.click();
  }
});

// Keyboard activation
dropZone.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault();
    photoInput.click();
  }
});

// File selected
photoInput.addEventListener('change', (e) => {
  const file = e.target.files[0];
  if (!file) return;
  
  // Validate type
  const validTypes = ['image/png', 'image/jpeg', 'image/gif', 'image/webp'];
  if (!validTypes.includes(file.type)) {
    showToast('Invalid file type. Use PNG, JPG, GIF, or WebP.', 'error');
    return;
  }
  
  // Validate size (16MB)
  if (file.size > 16 * 1024 * 1024) {
    showToast('File too large. Maximum 16MB.', 'error');
    return;
  }
  
  // Store file
  currentFile = file;
  currentPreviewUrl = URL.createObjectURL(file);
  
  // Show preview
  previewImage.src = currentPreviewUrl;
  previewImage.alt = 'Preview of ' + file.name;
  previewFilename.textContent = file.name;
  
  // Show preview card, hide drop zone content
  dropZoneContent.hidden = true;
  previewCard.hidden = false;
  dropZone.classList.add('has-file');
  
  // Enable submit button
  submitBtn.disabled = false;
});

// Remove file
removeFileBtn.addEventListener('click', (e) => {
  e.stopPropagation();
  currentFile = null;
  currentPreviewUrl = null;
  if (currentPreviewUrl) URL.revokeObjectURL(currentPreviewUrl);
  photoInput.value = '';
  
  dropZoneContent.hidden = false;
  previewCard.hidden = true;
  dropZone.classList.remove('has-file');
  submitBtn.disabled = true;
});

// Drag and drop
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
  if (file) {
    // Trigger the same logic as file input change
    const event = new Event('change', { bubbles: true });
    photoInput.files = e.dataTransfer.files;
    photoInput.dispatchEvent(event);
  }
});

// ========================================
// Upload Form Submission
// ========================================

const uploadForm = document.getElementById('upload-form');
uploadForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  
  if (!currentFile) {
    showToast('Please select a photo first.', 'warning');
    return;
  }
  
  // Show loading state
  submitBtn.disabled = true;
  formError.hidden = true;
  if (btnText) btnText.style.display = 'none';
  if (btnLoading) btnLoading.style.display = 'flex';
  
  try {
    const formData = new FormData();
    formData.append('photo', currentFile);
    
    const response = await fetch('/upload', {
      method: 'POST',
      body: formData,
      signal: AbortSignal.timeout(30000)
    });
    
    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || 'Upload failed');
    }
    
    if (!data.success) {
      throw new Error(data.error || 'Detection failed');
    }
    
    // Success - show results
    showResults(data.result, data.image_url);
    showToast('Detected ' + data.result.faces_detected + ' face(s)', 'success');
    
  } catch (error) {
    console.error('Upload error:', error);
    formError.hidden = false;
    formError.textContent = error.message;
    showToast(error.message, 'error');
  } finally {
    // Always reset button
    submitBtn.disabled = false;
    if (btnText) btnText.style.display = 'flex';
    if (btnLoading) btnLoading.style.display = 'none';
  }
});

// ========================================
// Show Detection Results
// ========================================

function showResults(result, originalImageUrl) {
  const resultsSection = document.getElementById('results-section');
  const originalImage = document.getElementById('original-image');
  const processedImage = document.getElementById('processed-image');
  const studentResultsGrid = document.getElementById('student-results-grid');
  const downloadBtn = document.getElementById('download-btn');
  
  // Store for download
  window.currentResults = { result, originalImageUrl };
  
  // Show images
  if (originalImage) {
    originalImage.src = originalImageUrl;
    originalImage.alt = 'Uploaded photo';
  }
  
  if (processedImage) {
    if (result.processed_image_path) {
      const processedUrl = result.processed_image_path.replace(/^.*[\/\\]static/, '/static');
      processedImage.src = processedUrl;
    } else {
      processedImage.src = originalImageUrl;
    }
    processedImage.alt = 'Photo with detected faces highlighted';
  }
  
  // Build student cards
  studentResultsGrid.innerHTML = '';
  
  if (result.recognized_students && result.recognized_students.length > 0) {
    result.recognized_students.forEach((student, index) => {
      const isKnown = !!student.student_id;
      const confidence = student.confidence || 0;
      
      let confidenceClass = 'low';
      let confidenceLabel = 'Low';
      if (confidence >= 80) { confidenceClass = 'high'; confidenceLabel = 'High'; }
      else if (confidence >= 50) { confidenceClass = 'medium'; confidenceLabel = 'Medium'; }
      
      const isUnidentified = confidence < 50;
      const isRecognized = isKnown && !isUnidentified;
      
      const displayName = isUnidentified ? 'Unidentified Student' : (student.name || 'Unknown Student');
      
      const item = document.createElement('div');
      item.className = 'student-card-result ' + (isRecognized ? 'known' : 'unknown');
      item.setAttribute('role', 'listitem');
      item.style.animationDelay = ((index + 1) * 0.1) + 's';
      
      item.innerHTML = `
        <div class="student-info-content">
          <div class="student-result-name">${escapeHtml(displayName)}</div>
          <div class="student-result-meta">
            <span class="confidence-badge ${confidenceClass}">${confidenceLabel}: ${confidence}% match</span>
            <span class="status-pill ${isRecognized ? 'recognized' : 'unknown'}">
              <span class="status-dot"></span>
              ${isRecognized ? 'RECOGNIZED' : 'UNIDENTIFIED'}
            </span>
            ${isRecognized ? '<span class="student-id-badge">ID: ' + escapeHtml(student.student_id) + '</span>' : ''}
          </div>
        </div>
      `;
      
      studentResultsGrid.appendChild(item);
    });
  } else {
    studentResultsGrid.innerHTML = `
      <div class="student-results-empty" role="status">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
          <circle cx="11" cy="11" r="8"/>
          <line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <h3>No Faces Detected</h3>
        <p>Try a clearer photo with visible faces.</p>
      </div>
    `;
  }
  
  // Show results section
  resultsSection.hidden = false;
  downloadBtn.hidden = false;
  
  // Scroll to results
  resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ========================================
// Download Result
// ========================================

const downloadBtn = document.getElementById('download-btn');
downloadBtn.addEventListener('click', () => {
  if (!window.currentResults?.result?.processed_image_path) {
    showToast('No processed image available.', 'warning');
    return;
  }
  
  const processedUrl = window.currentResults.result.processed_image_path.replace(/^.*[\/\\]static/, '/static');
  const link = document.createElement('a');
  link.href = processedUrl;
  link.download = 'face-detection-' + Date.now() + '.jpg';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  
  showToast('Download started', 'success');
});

// ========================================
// New Upload
// ========================================

const newUploadBtn = document.getElementById('new-upload-btn');
newUploadBtn.addEventListener('click', () => {
  document.getElementById('results-section').hidden = true;
  uploadForm.reset();
  currentFile = null;
  currentPreviewUrl = null;
  if (currentPreviewUrl) URL.revokeObjectURL(currentPreviewUrl);
  photoInput.value = '';
  
  dropZoneContent.hidden = false;
  previewCard.hidden = true;
  dropZone.classList.remove('has-file');
  submitBtn.disabled = true;
  
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

// ========================================
// Mobile Menu
// ========================================

const menuBtn = document.querySelector('.mobile-menu-btn');
const mobileMenu = document.getElementById('mobile-menu');

if (menuBtn && mobileMenu) {
  menuBtn.addEventListener('click', () => {
    const isExpanded = menuBtn.getAttribute('aria-expanded') === 'true';
    menuBtn.setAttribute('aria-expanded', !isExpanded);
    if (isExpanded) {
      mobileMenu.hidden = true;
    } else {
      mobileMenu.hidden = false;
    }
  });
  
  mobileMenu.querySelectorAll('a').forEach(link => {
    link.addEventListener('click', () => {
      menuBtn.setAttribute('aria-expanded', 'false');
      mobileMenu.hidden = true;
    });
  });
  
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !mobileMenu.hidden) {
      menuBtn.setAttribute('aria-expanded', 'false');
      mobileMenu.hidden = true;
    }
  });
}

// ========================================
// Toast Notifications
// ========================================

function showToast(message, type = 'info', duration = 5000) {
  const container = document.getElementById('toast-container');
  if (!container) return;
  
  const toast = document.createElement('div');
  toast.className = 'toast ' + type;
  toast.setAttribute('role', 'alert');
  
  const icons = {
    success: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    error: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
    warning: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>'
  };
  
  toast.innerHTML = `
    <span class="toast-icon" aria-hidden="true">${icons[type]}</span>
    <span class="toast-message">${escapeHtml(message)}</span>
    <button type="button" class="toast-close" aria-label="Dismiss">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
    </button>
  `;
  
  const closeBtn = toast.querySelector('.toast-close');
  closeBtn.addEventListener('click', () => {
    toast.style.animation = 'slideInRight 0.3s ease reverse';
    setTimeout(() => toast.remove(), 300);
  });
  
  container.appendChild(toast);
  
  if (duration > 0) {
    setTimeout(() => {
      toast.style.animation = 'slideInRight 0.3s ease reverse';
      setTimeout(() => toast.remove(), 300);
    }, duration);
  }
}

// ========================================
// Escape HTML
// ========================================

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// ========================================
// Initialize
// ========================================

document.addEventListener('DOMContentLoaded', () => {
  // Ensure submit button starts disabled
  if (submitBtn) submitBtn.disabled = true;
});