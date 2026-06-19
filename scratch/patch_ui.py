import os

html_path = 'templates/index.html'
with open(html_path, 'r', encoding='utf-8') as f:
    html = f.read()

# Define the exact blocks for replacement
old_block = """                                      <div class="form-group d-flex align-items-center justify-content-between" style="display: flex; align-items: center; justify-content: space-between;">
                                          <div>
                                              <label class="form-label" style="margin: 0;">Secure Encryption</label>
                                              <span class="text-muted small">Generate results under AES-256 layer</span>
                                          </div>
                                          <label class="switch"><input type="checkbox" id="setting-secure-encryption"><span class="slider"></span></label>
                                      </div>"""

new_block = """                                      <div class="form-group d-flex align-items-center justify-content-between" style="display: flex; align-items: center; justify-content: space-between;">
                                          <div>
                                              <label class="form-label" style="margin: 0;">Auto Redaction</label>
                                              <span class="text-muted small">Mask sensitive IDs in exports</span>
                                          </div>
                                          <label class="switch"><input type="checkbox" onchange="updateSetting('auto_redaction', this.checked)"><span class="slider"></span></label>
                                      </div>
                                      <div class="form-group d-flex align-items-center justify-content-between" style="display: flex; align-items: center; justify-content: space-between; margin-top: 10px;">
                                          <div>
                                              <label class="form-label" style="margin: 0;">AI Engine Mode</label>
                                          </div>
                                          <select onchange="updateSetting('ai_mode', this.value)" style="background: var(--bg-card); color: white; border: 1px solid var(--border); border-radius: 4px; padding: 2px 8px;">
                                            <option value="Standard">Standard</option>
                                            <option value="Premium">Premium</option>
                                          </select>
                                      </div>"""

if old_block in html:
    new_html = html.replace(old_block, new_block)
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(new_html)
    print("SUCCESS: UI Redaction and AI Mode patches applied to index.html")
else:
    print("ERROR: Target HTML block not found. Checking for variations...")
    # Fallback to a broader search if exact match fails
    if 'id="setting-secure-encryption"' in html:
        print("Broad match found - attempting manual splice...")
        # (Simplified splice logic if needed)
