// NexusPI Advanced Frontend
const API_BASE = '/api/v1';
let currentPage = 'dashboard';
let allProducts = [];
let analyticsCharts = { confidence: null, extraction: null };

// Page Navigation
function switchPage(page) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.getElementById(`page-${page}`).classList.add('active');
  document.querySelectorAll('.nav-item').forEach(item => item.classList.remove('active'));
  document.querySelector(`[data-page="${page}"]`).classList.add('active');
  document.getElementById('page-title').textContent = capitalizeWords(page);
  currentPage = page;
  loadPageData(page);
}

function loadPageData(page) {
  switch(page) {
    case 'dashboard':
      updateDashboard();
      break;
    case 'catalog':
      loadCatalog();
      break;
    case 'analytics':
      loadAnalytics();
      break;
    case 'validation':
      loadValidation();
      break;
    case 'insights':
      loadInsights();
      break;
    case 'compare':
      loadCompare();
      break;
  }
}

// Dashboard
async function updateDashboard() {
  try {
    const resp = await fetch(`${API_BASE}/stats`);
    if (!resp.ok) return;
    const stats = await resp.json();
    const avgConfidence = Number(stats.avg_confidence || 0);
    const extractionRate = Number(stats.extraction_rate || 0);
    const validationRate = Number(stats.validation_rate || 0);
    
    document.getElementById('stat-products').textContent = stats.total_products || 0;
    document.getElementById('stat-confidence').textContent = avgConfidence ? `${(avgConfidence * 100).toFixed(1)}%` : '—';
    document.getElementById('stat-updated').textContent = new Date().toLocaleTimeString();
    document.getElementById('extract-pct').textContent = `${(extractionRate * 100).toFixed(0)}%`;
    document.getElementById('valid-pct').textContent = `${(validationRate * 100).toFixed(0)}%`;
    
    document.getElementById('extract-fill').setAttribute('width', String(extractionRate * 100));
    document.getElementById('valid-fill').setAttribute('width', String(validationRate * 100));
  } catch(e) {
    console.error('Dashboard load failed:', e);
  }
}

// Single Product Enrichment
async function enrichSingle() {
  const name = document.getElementById('enrich-name').value;
  if (!name.trim()) {
    showToast('Product name is required', 'error');
    return;
  }
  
  const payload = {
    name: name,
    description: document.getElementById('enrich-desc').value,
    mfg_part_num: document.getElementById('enrich-pn').value,
    brand_hint: document.getElementById('enrich-brand').value,
    source_type: 'CATALOG'
  };
  
  try {
    const resp = await fetch(`${API_BASE}/enrich`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    if (!resp.ok) throw new Error(await resp.text());
    const result = await resp.json();
    
    document.getElementById('enrich-result').style.display = 'block';
    displayEnrichmentResult(result);
    showToast('Product enriched successfully!', 'success');
  } catch(e) {
    showToast('Enrichment failed: ' + e.message, 'error');
  }
}

function displayEnrichmentResult(result) {
  let html = `<div style="display:flex;flex-direction:column;gap:12px">`;
  html += `<div><span style="color:var(--text3);font-size:11px">Category:</span> <strong>${result.classification?.name || 'Unknown'}</strong></div>`;
  html += `<div><span style="color:var(--text3);font-size:11px">Confidence:</span> <strong>${(result.overall_confidence * 100).toFixed(1)}%</strong></div>`;
  html += `<div><span style="color:var(--text3);font-size:11px">Quality Score:</span> <strong>${(result.quality_score * 100).toFixed(1)}%</strong></div>`;
  
  if (result.fields && result.fields.length > 0) {
    html += `<div style="margin-top:12px"><span style="color:var(--text3);font-size:11px">Extracted Fields:</span>`;
    result.fields.forEach(f => {
      html += `<div class="tag" style="margin-top:6px"><strong>${f.label}:</strong> ${f.value}</div>`;
    });
    html += `</div>`;
  }
  
  html += `</div>`;
  document.getElementById('enrich-output').innerHTML = html;
}

// CSV Upload with Progress
function handleDrop(e) {
  e.preventDefault();
  const file = e.dataTransfer.files[0];
  if (file && file.name.endsWith('.csv')) handleFile(file);
}

async function handleFile(file) {
  if (!file || !file.name.endsWith('.csv')) {
    showToast('Please select a CSV file', 'error');
    return;
  }
  
  document.getElementById('upload-progress').style.display = 'block';
  const formData = new FormData();
  formData.append('file', file);
  
  try {
    const resp = await fetch(`${API_BASE}/enrich/csv`, {
      method: 'POST',
      body: formData
    });
    if (!resp.ok) throw new Error(await resp.text());
    const result = await resp.json();
    
    document.getElementById('prog-count').textContent = result.processed;
    document.getElementById('prog-pct').textContent = '100%';
    document.getElementById('prog-bar').style.width = '100%';
    showToast(`Processed ${result.processed} products!`, 'success');
    updateDashboard();
  } catch(e) {
    showToast('Upload failed: ' + e.message, 'error');
  }
}

// Catalog Management
async function loadCatalog() {
  try {
    const resp = await fetch(`${API_BASE}/products`);
    if (!resp.ok) return;
    allProducts = await resp.json();
    renderCatalog(allProducts);
  } catch(e) {
    console.error('Catalog load failed:', e);
  }
}

function renderCatalog(products) {
  const tbody = document.getElementById('catalog-table');
  if (products.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--text3);padding:40px">No products found</td></tr>';
    return;
  }
  
  tbody.innerHTML = products.map(p => `
    <tr>
      <td><strong>${p.name}</strong></td>
      <td><span class="badge badge-accent">${p.classification?.name || 'Unknown'}</span></td>
      <td>
        <div style="display:flex;align-items:center;gap:6px">
          <div class="conf-badge" style="background:${getConfColor(p.overall_confidence)};color:white">
            ${(p.overall_confidence * 100).toFixed(0)}%
          </div>
        </div>
      </td>
      <td>${p.fields?.length || 0}</td>
      <td>
        <svg style="width:24px;height:24px" viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="10" fill="none" stroke="var(--border)" stroke-width="2"/>
          <circle cx="12" cy="12" r="10" fill="none" stroke="var(--ok)" stroke-width="2" 
            stroke-dasharray="${2 * Math.PI * 10}" stroke-dashoffset="${2 * Math.PI * 10 * (1 - p.quality_score)}"
            style="transform:rotate(-90deg);transform-origin:center"/>
        </svg>
      </td>
      <td>
        <button class="btn btn-sm btn-secondary" onclick="viewProduct('${p.id}')">
          <i class="fas fa-eye"></i>
        </button>
      </td>
    </tr>
  `).join('');
}

function filterCatalog() {
  const search = document.getElementById('catalog-search').value.toLowerCase();
  const category = document.getElementById('catalog-filter').value;
  
  const filtered = allProducts.filter(p => {
    const matchSearch = !search || p.name.toLowerCase().includes(search) || 
                       p.classification?.name.toLowerCase().includes(search);
    const matchCat = !category || p.classification?.name.toLowerCase().includes(category);
    return matchSearch && matchCat;
  });
  
  renderCatalog(filtered);
}

function viewProduct(id) {
  const product = allProducts.find(p => p.id === id);
  if (product) {
    console.log('View product:', product);
    showToast('Opening product details...', 'info');
  }
}

// Analytics
async function loadAnalytics() {
  try {
    const resp = await fetch(`${API_BASE}/analytics`);
    if (!resp.ok) return;
    const data = await resp.json();
    
    if (analyticsCharts.confidence) analyticsCharts.confidence.destroy();
    if (analyticsCharts.extraction) analyticsCharts.extraction.destroy();
    
    const ctx1 = document.getElementById('chart-confidence');
    if (ctx1) {
      analyticsCharts.confidence = new Chart(ctx1, {
        type: 'doughnut',
        data: {
          labels: ['High (80%+)', 'Medium (50-80%)', 'Low (<50%)'],
          datasets: [{
            data: [data.high_conf || 0, data.med_conf || 0, data.low_conf || 0],
            backgroundColor: ['#1ec890', '#f0a030', '#e84060'],
            borderColor: '#0b0b16'
          }]
        },
        options: {responsive: true, maintainAspectRatio: false}
      });
    }
    
    const ctx2 = document.getElementById('chart-extraction');
    if (ctx2) {
      analyticsCharts.extraction = new Chart(ctx2, {
        type: 'bar',
        data: {
          labels: ['Extracted', 'Pending', 'Failed'],
          datasets: [{
            label: 'Fields',
            data: [data.extracted || 0, data.pending || 0, data.failed || 0],
            backgroundColor: ['#1ec890', '#e89830', '#e84060'],
            borderColor: '#0b0b16',
            borderWidth: 1
          }]
        },
        options: {responsive: true, maintainAspectRatio: false}
      });
    }
  } catch(e) {
    console.error('Analytics load failed:', e);
  }
}

// Validation Hub
async function loadValidation() {
  try {
    const resp = await fetch(`${API_BASE}/validation/summary`);
    if (!resp.ok) return;
    const data = await resp.json();
    
    document.getElementById('valid-pass').textContent = data.passing || 0;
    document.getElementById('valid-warn').textContent = data.warnings || 0;
    document.getElementById('valid-crit').textContent = data.critical || 0;
  } catch(e) {
    console.error('Validation load failed:', e);
  }
}

// AI Insights
async function loadInsights() {
  try {
    const resp = await fetch(`${API_BASE}/insights`);
    if (!resp.ok) return;
    const data = await resp.json();
    
    const recs = document.getElementById('insights-recommendations');
    if (data.recommendations && data.recommendations.length > 0) {
      recs.innerHTML = data.recommendations.map(r => 
        `<div style="padding:8px 0;border-bottom:1px solid var(--border)">${r}</div>`
      ).join('');
    }
  } catch(e) {
    console.error('Insights load failed:', e);
  }
}

// Advanced Search
async function advancedSearch() {
  const keywords = document.getElementById('search-keywords').value;
  const category = document.getElementById('search-category').value;
  const conf = document.getElementById('search-conf').value / 100;
  const brand = document.getElementById('search-brand').value;
  
  try {
    const params = new URLSearchParams({keywords, category, min_confidence: conf, brand});
    const resp = await fetch(`${API_BASE}/search?${params}`);
    if (!resp.ok) return;
    const results = await resp.json();
    
    const resultsDiv = document.getElementById('search-results');
    if (results.length === 0) {
      resultsDiv.innerHTML = '<div style="text-align:center;color:var(--text3);padding:40px">No results found</div>';
      return;
    }
    
    resultsDiv.innerHTML = results.map(r => `
      <div class="card" style="margin-bottom:12px">
        <div style="display:flex;justify-content:space-between;align-items:start">
          <div>
            <h4 style="font-size:13px;font-weight:700">${r.name}</h4>
            <p style="font-size:11px;color:var(--text3);margin-top:4px">${r.classification?.name}</p>
          </div>
          <span class="badge badge-accent">${(r.overall_confidence * 100).toFixed(0)}%</span>
        </div>
      </div>
    `).join('');
  } catch(e) {
    showToast('Search failed: ' + e.message, 'error');
  }
}

// Export Functions
async function exportCatalog() {
  exportAs('csv');
}

async function exportAs(format) {
  try {
    const resp = await fetch(`${API_BASE}/export?format=${format}`);
    if (!resp.ok) throw new Error('Export failed');
    const blob = await resp.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `nexuspi-export-${new Date().getTime()}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 500);
    showToast(`Exported as ${format.toUpperCase()}`, 'success');
  } catch(e) {
    showToast('Export failed: ' + e.message, 'error');
  }
}

async function compareSelectedProducts() {
  const left = document.getElementById('compare-left')?.value;
  const right = document.getElementById('compare-right')?.value;
  if (!left || !right || left === right) {
    showToast('Select two different products to compare', 'warn');
    return;
  }
  try {
    const resp = await fetch(`${API_BASE}/products/compare?product_a=${encodeURIComponent(left)}&product_b=${encodeURIComponent(right)}`);
    if (!resp.ok) throw new Error('Comparison failed');
    const data = await resp.json();
    const result = document.getElementById('compare-result');
    result.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="badge badge-accent">${data.left.name}</div>
          <div style="margin-top:12px;line-height:1.8">
            <div>Quality: ${(data.left.quality_score * 100).toFixed(1)}%</div>
            <div>Confidence: ${(data.left.overall_confidence * 100).toFixed(1)}%</div>
            <div>Category: ${data.left.classification?.name || 'N/A'}</div>
          </div>
        </div>
        <div class="card">
          <div class="badge badge-accent">${data.right.name}</div>
          <div style="margin-top:12px;line-height:1.8">
            <div>Quality: ${(data.right.quality_score * 100).toFixed(1)}%</div>
            <div>Confidence: ${(data.right.overall_confidence * 100).toFixed(1)}%</div>
            <div>Category: ${data.right.classification?.name || 'N/A'}</div>
          </div>
        </div>
      </div>
    `;
  } catch (e) {
    showToast(e.message, 'error');
  }
}

// Load Compare Page with Product Dropdowns
async function loadCompare() {
  try {
    console.log('loadCompare() called, API_BASE:', API_BASE);
    const url = `${API_BASE}/products?skip=0&limit=100`;
    console.log('Fetching from:', url);
    
    const resp = await fetch(url);
    console.log('Response status:', resp.status, resp.ok);
    
    if (!resp.ok) {
      console.error('Failed to fetch products:', resp.status);
      return;
    }
    
    const products = await resp.json();
    console.log('Products fetched:', products.length);
    
    const leftSelect = document.getElementById('compare-left');
    const rightSelect = document.getElementById('compare-right');
    
    if (!leftSelect || !rightSelect) {
      console.error('Select elements not found');
      return;
    }
    
    // Clear existing options
    leftSelect.innerHTML = '<option value="">Select product</option>';
    rightSelect.innerHTML = '<option value="">Select product</option>';
    
    // Populate with actual products
    products.forEach((product, idx) => {
      const displayName = `${product.name}`;
      
      const option1 = document.createElement('option');
      option1.value = product.id;
      option1.textContent = displayName;
      leftSelect.appendChild(option1);
      
      const option2 = document.createElement('option');
      option2.value = product.id;
      option2.textContent = displayName;
      rightSelect.appendChild(option2);
      
      if (idx === 0) console.log('First product added:', product.name);
    });
    
    console.log('Dropdowns populated with', products.length, 'products');
  } catch (e) {
    console.error('Compare load failed:', e.message, e);
  }
}

// Utilities
function capitalizeWords(str) {
  return str.split('-').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
}

function getConfColor(conf) {
  if (conf >= 0.8) return '#1ec890';
  if (conf >= 0.5) return '#f0a030';
  return '#e84060';
}

function showToast(msg, type = 'info') {
  const toast = document.createElement('div');
  toast.className = 'toast';
  const icons = {success: '✓', error: '✗', info: 'ℹ', warn: '⚠'};
  toast.innerHTML = `<span>${icons[type] || 'i'}</span> ${msg}`;
  document.body.appendChild(toast);
  setTimeout(() => toast.style.animation = 'slideIn .3s ease reverse forwards', 2500);
  setTimeout(() => toast.remove(), 2800);
}

function toggleSettings() {
  showToast('Settings panel would open here', 'info');
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
  updateDashboard();
  setInterval(updateDashboard, 30000);
});
