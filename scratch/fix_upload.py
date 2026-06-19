with open(r'e:\IPCV-main\templates\index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Find exact upload section boundaries
start_marker = '<!-- VIEW: UPLOAD SCREEN -->'
end_marker = '<!-- VIEW: PROCESSING SCREEN -->'

start_idx = content.find(start_marker)
end_idx = content.find(end_marker)

if start_idx == -1 or end_idx == -1:
    print("ERROR: Could not find markers")
    exit(1)

# The indentation prefix before the marker
prefix = '                '

new_upload_section = prefix + '''<!-- VIEW: UPLOAD SCREEN -->
                <section id="view-upload" class="view-section">
                    <div class="upload-container">

                        <!-- Info Banner -->
                        <div style="margin-bottom: 1.5rem; padding: 1rem 1.25rem; border-radius: 10px; background: rgba(99,102,241,0.08); border: 1px solid rgba(99,102,241,0.2); display: flex; align-items: center; gap: 0.75rem;">
                            <i data-lucide="info" style="color: var(--primary); flex-shrink: 0;"></i>
                            <span style="font-size: 0.85rem; color: var(--text-muted);">
                                Upload individual documents <strong>or a ZIP file containing your dataset</strong>. The AI will classify each document as <strong>GST Document, PAN Card, Invoice, Bill</strong> or <strong>Unknown</strong>.
                            </span>
                        </div>

                        <!-- Drop Zone -->
                        <div class="drop-zone" id="drop-zone"
                             onclick="document.getElementById('file-upload').click()"
                             ondragover="event.preventDefault(); this.classList.add('drag-active');"
                             ondragleave="this.classList.remove('drag-active');"
                             ondrop="handleDrop(event)">
                            <i data-lucide="cloud-upload"></i>
                            <h2>Secure Document Ingestion</h2>
                            <p>Drag &amp; drop files or a <strong>ZIP dataset</strong> here, or click to browse</p>
                            <input type="file" id="file-upload" multiple accept=".jpg,.jpeg,.png,.bmp,.tiff,.pdf,.zip" style="display: none;" onchange="handleUpload(event)">
                        </div>
                        <div class="mt-4 text-center" style="display: flex; gap: 0.5rem; justify-content: center; flex-wrap: wrap;">
                            <span class="badge badge-blue">PDF</span>
                            <span class="badge badge-green">JPG / PNG</span>
                            <span class="badge" style="background: rgba(245,158,11,0.15); color: #F59E0B; border: 1px solid rgba(245,158,11,0.3); border-radius:6px; padding:0.2rem 0.6rem;">TIFF / BMP</span>
                            <span class="badge" style="background: rgba(139,92,246,0.15); color: #8B5CF6; border: 1px solid rgba(139,92,246,0.3); border-radius:6px; padding:0.2rem 0.6rem;">ZIP Dataset</span>
                        </div>

                        <!-- Upload Progress -->
                        <div id="upload-progress-wrap" style="display:none; margin-top: 1.5rem;">
                            <div style="display:flex; justify-content:space-between; font-size:0.8rem; color:var(--text-muted); margin-bottom:0.4rem;">
                                <span>Uploading to secure vault...</span>
                                <span id="upload-progress-pct">0%</span>
                            </div>
                            <div style="height:6px; background:var(--bg-secondary); border-radius:4px; overflow:hidden;">
                                <div id="upload-progress-bar" style="height:100%; width:0%; background:var(--primary); transition:width 0.3s ease;"></div>
                            </div>
                        </div>

                        <!-- File List -->
                        <div id="upload-file-list" class="file-list"></div>

                        <!-- Start Analysis Button -->
                        <div id="start-scan-container" style="display: none; margin-top: 2rem; text-align: center; flex-direction: column; gap: 0.75rem;">
                            <div id="file-count-badge" style="font-size: 0.85rem; color: var(--text-muted);"></div>
                            <button class="btn-action w-100" style="background: var(--primary); color: white; border: none; padding: 1.25rem; flex-direction: row; gap: 0.5rem; justify-content: center;" onclick="runEngine()">
                                <i data-lucide="zap"></i>
                                <span class="fw-bold" style="font-size: 1.125rem;">Start AI Classification &amp; Segregation</span>
                            </button>
                        </div>

                        <!-- Clear Vault Button -->
                        <div id="clear-vault-container" style="display: none; margin-top: 1rem; text-align: center;">
                            <button class="btn-action w-100" style="background: var(--error); color: white; border: none; padding: 1rem; flex-direction: row; gap: 0.5rem; justify-content: center;" onclick="clearInputVault()">
                                <i data-lucide="trash-2"></i>
                                <span class="fw-bold">Clear Input Vault</span>
                            </button>
                        </div>
                    </div>
                </section>

                '''

new_content = content[:start_idx] + new_upload_section + content[end_idx:]

with open(r'e:\IPCV-main\templates\index.html', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('SUCCESS: Upload section replaced.')
