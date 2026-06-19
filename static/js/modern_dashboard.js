/**
 * Vision-Based Document Segregation System
 * Final Production Dashboard Logic - Performance Optimized
 */

// ---------------------------------------------------------
// 1. Global State & Elements
// ---------------------------------------------------------
const state = {
    view: 'dashboard',
    sidebarCollapsed: false,
    processing: false,
    results: [],
    stats: { total: 0, processedToday: 0, accuracy: 98.4, pending: 0 },
    settings: {}
};

const elements = {
    get sidebar() { return document.getElementById('sidebar'); },
    get viewSections() { return document.querySelectorAll('.view-section'); },
    get navLinks() { return document.querySelectorAll('.nav-link'); },
    get console() { return document.getElementById('console'); },
    get progressBar() { return document.getElementById('process-progress'); },
    get fileResultsTable() { return document.getElementById('file-results-body'); }
};

const socket = io();
const fileDetailsMap = {};

// ---------------------------------------------------------
// 2. Navigation & UI View Switching
// ---------------------------------------------------------
function switchView(viewId) {
    state.view = viewId;
    
    document.querySelectorAll('.view-section').forEach(s => {
        s.style.display = 'none';
        s.classList.remove('active');
    });

    const target = document.getElementById(`view-${viewId}`);
    if (target) {
        target.style.display = 'block';
        setTimeout(() => target.classList.add('active'), 10);
        
        // Load operational settings if entering settings view
        if (viewId === 'settings') {
            loadSettings();
        }
        
        // Refresh analytics data if entering analytics view
        if (viewId === 'analytics') {
            refreshAnalytics();
        }
    }

    document.querySelectorAll('.nav-link').forEach(l => {
        const linkView = l.getAttribute('onclick')?.match(/'([^']+)'/)?.[1];
        l.classList.toggle('active', linkView === viewId);
    });

    window.scrollTo({ top: 0, behavior: 'smooth' });
}

function toggleSidebar() {
    state.sidebarCollapsed = !state.sidebarCollapsed;
    const sidebar = document.querySelector('.sidebar');
    if (sidebar) {
        sidebar.classList.toggle('collapsed', state.sidebarCollapsed);
        sidebar.classList.toggle('mobile-open', !state.sidebarCollapsed);
    }
}

// ---------------------------------------------------------
// 3. Document Ingestion (Upload & Vault)
// ---------------------------------------------------------
function startIngestion() {
    switchView('upload');
}

function handleUpload(event) {
    const files = event.target.files;
    if (!files.length) return;
    uploadFiles(files);
}

function handleDrop(event) {
    event.preventDefault();
    const dz = document.getElementById('drop-zone');
    if (dz) dz.classList.remove('drag-active');
    const files = event.dataTransfer.files;
    if (!files.length) return;
    uploadFiles(files);
}

function uploadFiles(files) {
    addLog(`Ingesting ${files.length} document(s) into secure vault...`, 'info');
    
    const progressWrap = document.getElementById('upload-progress-wrap');
    const progressBar = document.getElementById('upload-progress-bar');
    const progressPct = document.getElementById('upload-progress-pct');
    if (progressWrap) progressWrap.style.display = 'block';

    const formData = new FormData();
    for (let f of files) formData.append('files', f);
    
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/upload');
    
    xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) {
            const pct = Math.round((e.loaded / e.total) * 100);
            if (progressBar) progressBar.style.width = pct + '%';
            if (progressPct) progressPct.textContent = pct + '%';
        }
    };
    
    xhr.onload = () => {
        if (progressWrap) progressWrap.style.display = 'none';
        try {
            const data = JSON.parse(xhr.responseText);
            showToast('Vault Ready', `${data.count} file(s) uploaded successfully`, 'success');
            addLog(`Vault Ingestion Successful: ${data.count} file(s) ready for analysis`, 'success');
            refreshStats();
            updateUploadList(files, data.count);
        } catch (e) {
            addLog('Upload response error', 'error');
        }
    };
    
    xhr.onerror = () => {
        if (progressWrap) progressWrap.style.display = 'none';
        addLog('Upload failed — check network connection', 'error');
    };
    
    xhr.send(formData);
}

function updateUploadList(files, totalCount) {
    const container = document.getElementById('upload-file-list');
    if (!container) return;
    container.innerHTML = '';
    
    Array.from(files).forEach(file => {
        const isZip = file.name.toLowerCase().endsWith('.zip');
        const item = document.createElement('div');
        item.className = 'file-item';
        item.innerHTML = `
            <i data-lucide="${isZip ? 'archive' : 'file-text'}" style="color: ${isZip ? '#8B5CF6' : 'var(--primary)'}"></i>
            <div class="file-details">
                <div class="file-name">${file.name}</div>
                <div class="file-info">${(file.size / 1024).toFixed(1)} KB${isZip ? ' • ZIP Dataset' : ' • READY'}</div>
            </div>
            <span class="badge badge-green" style="margin-left: auto;">Uploaded</span>
        `;
        container.appendChild(item);
    });
    refreshIcons();

    // Update count badge
    const badge = document.getElementById('file-count-badge');
    const count = totalCount || files.length;
    if (badge) badge.textContent = `${count} file(s) queued for AI analysis`;

    // Show action buttons
    const startBtn = document.getElementById('start-scan-container');
    const clearBtn = document.getElementById('clear-vault-container');
    if (startBtn) startBtn.style.display = 'flex';
    if (clearBtn) clearBtn.style.display = 'block';
}

function clearInputVault() {
    fetch('/api/clear-inputs', { method: 'POST' })
        .then(res => res.json())
        .then(data => {
            showToast('Vault Cleared', 'All input documents purged securely', 'info');
            const container = document.getElementById('upload-file-list');
            if (container) container.innerHTML = '';
            document.getElementById('start-scan-container').style.display = 'none';
            document.getElementById('clear-vault-container').style.display = 'none';
            refreshStats();
        });
}

// ---------------------------------------------------------
// 4. AI Engine Control
// ---------------------------------------------------------
function runEngine() {
    switchView('processing');
    addLog('Engaging Core AI Pipeline...', 'info');
    
    fetch('/api/process', { method: 'POST' })
        .then(res => res.json())
        .then(data => {
            if (data.error) showToast('Engine Error', data.error, 'error');
            else addLog('Processing sequence initiated in background.', 'info');
        });
}

// ---------------------------------------------------------
// 5. Real-Time Socket Interactivity
// ---------------------------------------------------------
socket.on('status', (data) => {
    if (data.phase === 'processing') {
        state.processing = true;
        updateProgressBar(data.current, data.total);
        addLog(data.message, 'info');
        document.getElementById('processing-filename').innerText = data.file;
    } else if (data.phase === 'completed') {
        state.processing = false;
        addLog('Total batch processing operation completed successfully.', 'success');
        showToast('Processing Done', 'Document Segregated correctly.', 'success');
        document.getElementById('next-page-container').style.display = 'block';
        
        if (data.results && data.results.by_type) {
            renderCharts(data.results.by_type);
        }
        refreshStats();
    } else if (data.phase === 'error') {
        addLog(`Critical Engine Error: ${data.message}`, 'error');
    }
});

socket.on('file_done', (data) => {
    addFileResult(data);
    const roiEl = document.getElementById('stat-roi');
    if (roiEl) {
        let current = parseFloat(roiEl.innerText) || 0;
        roiEl.innerText = (current + 0.15).toFixed(1);
    }
});

function addFileResult(doc) {
    const tbody = elements.fileResultsTable;
    if (!tbody) return;
    
    const confidence = (doc.confidence * 100).toFixed(1);
    const row = document.createElement('tr');
    row.innerHTML = `
        <td class="mono" style="font-size: 0.75rem;">${doc.file || 'Unknown'}</td>
        <td contenteditable="true" onblur="updateField('${doc.file}', 'document_type', this)">
            <span class="badge badge-blue">${doc.type || 'Unknown'}</span>
        </td>
        <td>
            <div style="display: flex; align-items: center; gap: 0.5rem;">
                <div style="flex: 1; height: 4px; background: rgba(255,255,255,0.1); border-radius: 2px; overflow: hidden; min-width: 60px;">
                    <div style="width: ${confidence}%; height: 100%; background: var(--primary);"></div>
                </div>
                <span class="fw-bold" style="font-size: 0.75rem;">${confidence}%</span>
            </div>
        </td>
        <td><span class="status-badge badge-success">${doc.status || 'Success'}</span></td>
        <td><i data-lucide="info" class="icon-btn" size="16"></i></td>
    `;
    tbody.prepend(row);
    refreshIcons();
}

function addLog(msg, type = 'default') {
    const console = document.getElementById('console');
    if (!console) return;
    const line = document.createElement('div');
    line.className = `console-line log-${type}`;
    line.innerHTML = `<span class="log-timestamp">${new Date().toLocaleTimeString()}</span> ${msg}`;
    console.appendChild(line);
    console.scrollTop = console.scrollHeight;
}

function updateProgressBar(current, total) {
    const progress = (current / total) * 100;
    const bar = document.getElementById('process-progress');
    if (bar) bar.style.width = `${progress}%`;
}

// ---------------------------------------------------------
// 6. Distribution Charts (Chart.js)
// ---------------------------------------------------------
function renderCharts(data) {
    const ctx = document.getElementById('typeDistributionChart');
    if (!ctx) return;
    
    if (window.distChart) window.distChart.destroy();
    
    const coreTypes = ['Invoice', 'Bill', 'PAN Card', 'GST Document', 'Unknown'];
    const chartData = coreTypes.map(type => data[type] || 0);
    const total = chartData.reduce((a, b) => a + b, 0);
    
    window.distChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: coreTypes.map((t, i) => `${t} (${chartData[i]})`),
            datasets: [{
                data: chartData,
                backgroundColor: ['#6366F1', '#10B981', '#F59E0B', '#8B5CF6', '#EF4444'],
                borderWidth: 0,
                hoverOffset: 15
            }]
        },
        options: {
            cutout: '70%',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: { color: '#94A3B8', usePointStyle: true, padding: 12, font: { family: 'Inter', size: 10 } }
                },
                tooltip: {
                    callbacks: {
                        label: (ctx) => {
                            const pct = total > 0 ? ((ctx.parsed / total) * 100).toFixed(1) : 0;
                            return ` ${ctx.label}: ${ctx.parsed} docs (${pct}%)`;
                        }
                    }
                }
            }
        }
    });
}

// ---------------------------------------------------------
// 6.5 Insight Analytics Logic
// ---------------------------------------------------------
function refreshAnalytics() {
    addLog('Refreshing intelligence insights...', 'info');
    fetch('/api/analytics')
        .then(res => res.json())
        .then(data => {
            // Update Text Metrics
            if (document.getElementById('ana-accuracy')) document.getElementById('ana-accuracy').innerText = (data.avg_confidence || 0) + '%';
            if (document.getElementById('ana-success')) document.getElementById('ana-success').innerText = (data.success_rate || 0) + '%';
            if (document.getElementById('ana-total')) document.getElementById('ana-total').innerText = data.total_docs || 0;

            // Handle Demo State
            const demoBadge = document.getElementById('demo-data-badge');
            if (demoBadge) demoBadge.style.display = data.is_demo ? 'inline-block' : 'none';

            // Render Charts with premium styling
            renderVolumeTrend(data.time_labels || [], data.volume_data || []);
            renderConfidenceDist(data.conf_dist || {});
            renderVendorSpend(data.top_vendors || {});
            
            addLog('Intelligence insights updated successfully.', 'success');
        })
        .catch(err => {
            showToast('Analytics Error', 'Failed to fetch insights', 'error');
            addLog(`Analytics sync failed: ${err}`, 'error');
        });
}

function renderVolumeTrend(labels, data) {
    const ctx = document.getElementById('volumeTrendChart');
    if (!ctx) return;
    const canvasCtx = ctx.getContext('2d');
    const gradient = canvasCtx.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, 'rgba(99, 102, 241, 0.4)');
    gradient.addColorStop(1, 'rgba(99, 102, 241, 0)');

    if (window.volumeChart) window.volumeChart.destroy();

    window.volumeChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Docs Processed',
                data: data,
                borderColor: '#6366F1',
                backgroundColor: gradient,
                fill: true,
                tension: 0.4,
                pointRadius: 6,
                pointHoverRadius: 8,
                pointBackgroundColor: '#fff',
                pointBorderColor: '#6366F1',
                pointBorderWidth: 3
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { 
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(15, 23, 42, 0.9)',
                    padding: 12,
                    titleFont: { family: 'Inter', size: 14, weight: 'bold' },
                    bodyFont: { family: 'Inter', size: 13 }
                }
            },
            scales: {
                y: { 
                    beginAtZero: true, 
                    grid: { color: 'rgba(255,255,255,0.05)', drawBorder: false },
                    ticks: { color: '#94A3B8', font: { family: 'Inter' } }
                },
                x: { 
                    grid: { display: false },
                    ticks: { color: '#94A3B8', font: { family: 'Inter' } }
                }
            }
        }
    });
}

function renderConfidenceDist(dist) {
    const ctx = document.getElementById('confidenceDistChart');
    if (!ctx) return;
    if (window.confDistChart) window.confDistChart.destroy();

    const labels = Object.keys(dist);
    const values = Object.values(dist);

    window.confDistChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: ['#10B981', '#F59E0B', '#EF4444'],
                hoverOffset: 15,
                borderWidth: 0
            }]
        },
        options: {
            cutout: '75%',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { 
                    position: 'bottom', 
                    labels: { color: '#94A3B8', usePointStyle: true, padding: 25, font: { family: 'Inter', size: 11 } } 
                },
                tooltip: {
                    backgroundColor: 'rgba(15, 23, 42, 0.9)',
                    padding: 12,
                    bodyFont: { family: 'Inter' }
                }
            }
        }
    });
}

function renderVendorSpend(vendors) {
    const ctx = document.getElementById('vendorSpendChart');
    if (!ctx) return;
    const canvasCtx = ctx.getContext('2d');
    const gradient = canvasCtx.createLinearGradient(0, 0, 400, 0);
    gradient.addColorStop(0, 'rgba(139, 92, 246, 0.8)');
    gradient.addColorStop(1, 'rgba(99, 102, 241, 0.6)');

    if (window.vendorChart) window.vendorChart.destroy();

    const labels = Object.keys(vendors);
    const data = Object.values(vendors);

    window.vendorChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Spend (INR)',
                data: data,
                backgroundColor: gradient,
                borderRadius: 8,
                barThickness: 24
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: { 
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(15, 23, 42, 0.9)',
                    padding: 12,
                    bodyFont: { family: 'Inter' }
                }
            },
            scales: {
                x: { 
                    grid: { color: 'rgba(255,255,255,0.05)', drawBorder: false },
                    ticks: { color: '#94A3B8', font: { family: 'Inter' } }
                },
                y: { 
                    grid: { display: false },
                    ticks: { color: '#94A3B8', font: { family: 'Inter' } }
                }
            }
        }
    });
}


function showToast(title, message, type = 'info') {
    let toast = document.querySelector('.glass-toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.className = `glass-toast toast-${type}`;
        document.body.appendChild(toast);
    } else {
        toast.className = `glass-toast visible toast-${type}`;
    }

    toast.innerHTML = `<div class="toast-content">
        <div class="toast-title">${title}</div>
        <div class="toast-body">${message}</div>
    </div>`;
    
    setTimeout(() => toast.classList.add('visible'), 10);
    setTimeout(() => {
        toast.classList.remove('visible');
    }, 4000);
}

function refreshIcons() {
    if (window.lucide) lucide.createIcons();
}

// ---------------------------------------------------------
// 7. Settings & System Stats
// ---------------------------------------------------------
function refreshStats() {
    fetch('/api/stats')
        .then(res => res.json())
        .then(data => {
            const today = document.getElementById('kpi-today');
            if (today) today.innerText = data.input_files;
            
            const total = document.getElementById('kpi-total');
            if (total) total.innerText = data.total_processed || data.input_files;
            
            const accuracy = document.getElementById('kpi-accuracy');
            if (accuracy) accuracy.innerText = data.accuracy || 98.4;

            const roi = document.getElementById('stat-roi');
            if (roi) roi.innerText = (data.roi || 0).toFixed(1);

            const outputCount = document.getElementById('kpi-output');
            if (outputCount) outputCount.innerText = data.output_files;
            
            const startScanBtn = document.getElementById('start-scan-container');
            const vaultBtn = document.getElementById('clear-vault-container');
            
            if (data.input_files > 0) {
                if (startScanBtn) startScanBtn.style.display = 'flex';
                if (vaultBtn) vaultBtn.style.display = 'block';
            }
        });
}

async function updateField(filename, field, element) {
    const val = element.innerText.trim();
    fetch('/api/update_document', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename, field, value: val })
    }).then(() => {
        element.closest('tr').style.background = 'rgba(16, 185, 129, 0.1)';
        setTimeout(() => element.closest('tr').style.background = '', 500);
    });
}

// ---------------------------------------------------------
// 8. Settings Page Logic
// ---------------------------------------------------------
function switchSettingsTab(tabId, btn) {
    // Hide all panes
    document.querySelectorAll('.settings-pane').forEach(p => p.style.display = 'none');
    
    // Show target pane
    const pane = document.getElementById(`settings-pane-${tabId}`);
    if (pane) pane.style.display = 'grid';
    
    // Update tab buttons
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
}

// OCR Mode Info Cards
function updateOcrInfo(mode) {
    const card = document.getElementById('ocr-info-card');
    if (!card) return;
    const info = {
        'Hybrid (Tesseract + EasyOCR)': {
            icon: '🔍', label: 'Hybrid Mode (Recommended)',
            color: 'var(--primary)', bg: 'rgba(99,102,241,0.08)', border: 'rgba(99,102,241,0.2)',
            desc: 'First runs Tesseract OCR for speed. If confidence is low (<70%), automatically switches to EasyOCR for better accuracy. Best for most financial documents — balances speed and accuracy.'
        },
        'High Speed (Tesseract)': {
            icon: '⚡', label: 'High Speed Mode',
            color: '#F59E0B', bg: 'rgba(245,158,11,0.08)', border: 'rgba(245,158,11,0.2)',
            desc: 'Uses only Tesseract OCR — the fastest option. Best for clear, high-quality scans with good contrast. May miss text on noisy or low-quality document images.'
        },
        'Deep Analysis (Cloud Vision)': {
            icon: '🧠', label: 'Deep Analysis Mode',
            color: '#10B981', bg: 'rgba(16,185,129,0.08)', border: 'rgba(16,185,129,0.2)',
            desc: 'Uses EasyOCR (deep learning-based) for extraction. Slower but handles complex layouts, handwriting, stamps, and noisy/blurred documents much better than Tesseract.'
        }
    };
    const i = info[mode] || info['Hybrid (Tesseract + EasyOCR)'];
    card.style.background = i.bg;
    card.style.border = `1px solid ${i.border}`;
    card.innerHTML = `<strong style="color:${i.color};">${i.icon} ${i.label}</strong><br>${i.desc}`;
}

// Classification Logic Info Cards
function updateClassificationInfo(mode) {
    const card = document.getElementById('classification-info-card');
    if (!card) return;
    const info = {
        'Hybrid Engine': {
            icon: '⚡', label: 'Hybrid Engine (Recommended)',
            color: '#10B981', bg: 'rgba(16,185,129,0.08)', border: 'rgba(16,185,129,0.2)',
            desc: 'Combines ML model predictions with keyword-rule scoring. If both agree, confidence is boosted. If they conflict, rules take priority to prevent hallucinations. Produces the highest accuracy for GST, PAN, Invoice & Bill classification.'
        },
        'Deep Learning (CNN + Transformer)': {
            icon: '🤖', label: 'Deep Learning Mode',
            color: 'var(--primary)', bg: 'rgba(99,102,241,0.08)', border: 'rgba(99,102,241,0.2)',
            desc: 'Uses the trained Random Forest / Transformer ML model only. Fast and intelligent when the model is well-trained. Falls back to rule-based if the model confidence is very low. May underperform on document types not seen during training.'
        },
        'Rule-based (Regex + Keywords)': {
            icon: '📋', label: 'Rule-based Mode',
            color: '#F59E0B', bg: 'rgba(245,158,11,0.08)', border: 'rgba(245,158,11,0.2)',
            desc: 'Uses pre-defined keyword matching and regex patterns only. 100% transparent and explainable — no ML involved. Best when documents follow strict formats. Slower to adapt to new document styles but very reliable for known formats.'
        }
    };
    const i = info[mode] || info['Hybrid Engine'];
    card.style.background = i.bg;
    card.style.border = `1px solid ${i.border}`;
    card.innerHTML = `<strong style="color:${i.color};">${i.icon} ${i.label}</strong><br>${i.desc}`;
}

function loadSettings() {
    addLog('Fetching system configuration...', 'info');
    fetch('/api/settings')
        .then(res => res.json())
        .then(data => {
            state.settings = data;
            
            // Populate fields
            if (document.getElementById('setting-ocr-mode')) document.getElementById('setting-ocr-mode').value = data.ocr_mode;
            if (document.getElementById('setting-gpu-acceleration')) document.getElementById('setting-gpu-acceleration').checked = data.gpu_acceleration;
            if (document.getElementById('setting-parallel-workers')) document.getElementById('setting-parallel-workers').value = data.parallel_workers;
            if (document.getElementById('setting-classification-logic')) document.getElementById('setting-classification-logic').value = data.classification_logic;
            if (document.getElementById('setting-auto-correction')) document.getElementById('setting-auto-correction').checked = data.auto_correction;
            if (document.getElementById('setting-confidence')) {
                document.getElementById('setting-confidence').value = data.confidence_threshold;
                document.getElementById('confidence-val').innerText = data.confidence_threshold;
            }
            if (document.getElementById('setting-cloud-sync')) document.getElementById('setting-cloud-sync').checked = data.cloud_sync;
            if (document.getElementById('setting-auto-cleanup')) document.getElementById('setting-auto-cleanup').checked = data.auto_cleanup;
            if (document.getElementById('setting-secure-encryption')) document.getElementById('setting-secure-encryption').checked = data.secure_encryption;
            if (document.getElementById('setting-high-speed-mode')) document.getElementById('setting-high-speed-mode').checked = data.high_speed_mode;
            if (document.getElementById('setting-export-location')) document.getElementById('setting-export-location').value = data.export_location;
            if (document.getElementById('setting-retention-period')) document.getElementById('setting-retention-period').value = data.retention_period;
            if (document.getElementById('setting-output-format')) document.getElementById('setting-output-format').value = data.output_format;
            
            // Update dynamic info cards to reflect loaded values
            updateOcrInfo(data.ocr_mode || 'Hybrid (Tesseract + EasyOCR)');
            updateClassificationInfo(data.classification_logic || 'Hybrid Engine');
            
            addLog('System settings loaded successfully.', 'success');
        })
        .catch(err => addLog(`Failed to load settings: ${err}`, 'error'));
}

function saveSettings() {
    const settings = {
        ocr_mode: document.getElementById('setting-ocr-mode').value,
        gpu_acceleration: document.getElementById('setting-gpu-acceleration').checked,
        parallel_workers: parseInt(document.getElementById('setting-parallel-workers').value),
        classification_logic: document.getElementById('setting-classification-logic').value,
        auto_correction: document.getElementById('setting-auto-correction').checked,
        confidence_threshold: parseInt(document.getElementById('setting-confidence').value),
        cloud_sync: document.getElementById('setting-cloud-sync').checked,
        auto_cleanup: document.getElementById('setting-auto-cleanup').checked,
        secure_encryption: document.getElementById('setting-secure-encryption').checked,
        high_speed_mode: document.getElementById('setting-high-speed-mode').checked,
        export_location: document.getElementById('setting-export-location').value,
        retention_period: parseInt(document.getElementById('setting-retention-period').value),
        output_format: document.getElementById('setting-output-format').value
    };

    addLog('Saving updated preferences to vault...', 'info');
    
    fetch('/api/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings)
    })
    .then(res => res.json())
    .then(data => {
        showToast('Settings Saved', 'System configuration updated successfully', 'success');
        addLog('Preferences persisted to encrypted storage.', 'success');
        state.settings = settings;
    })
    .catch(err => {
        showToast('Save Error', 'Failed to update configuration', 'error');
        addLog(`Settings save failed: ${err}`, 'error');
    });
}

// ---------------------------------------------------------
// 9. Initialization
// ---------------------------------------------------------
document.addEventListener('DOMContentLoaded', () => {
    refreshStats();
    if (window.lucide) lucide.createIcons();
});
