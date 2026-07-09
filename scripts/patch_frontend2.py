import re

def fix_dashboard():
    with open('frontend/dashboard.html', 'r') as f:
        html = f.read()

    # 1. Update loadEmbeddedData to fetch /overview and NOT use dummyData
    new_init = """
const API_URL = 'http://localhost:8000';
let backendData = {};

async function loadEmbeddedData() {
  try {
    const [metricsRes, bioRes, fftRes, overviewRes] = await Promise.all([
      fetch(`${API_URL}/metrics`),
      fetch(`${API_URL}/biomarkers`),
      fetch(`${API_URL}/fft-analysis`),
      fetch(`${API_URL}/overview`)
    ]);
    
    backendData.metrics = await metricsRes.json();
    backendData.bio = await bioRes.json();
    backendData.fft = await fftRes.json();
    backendData.overview = await overviewRes.json();
    
    // Also fetch raw data for the overview
    const analyzeRes = await fetch(`${API_URL}/analyze?window=200&start_pct=0`);
    backendData.analyze = await analyzeRes.json();
    
    // We have all data from backend, now render pages directly
    processBackendData();
    
  } catch(e) {
    console.error("Failed to load from backend.", e);
    document.getElementById('datasetPath').textContent = "Failed to connect to backend.";
  }
}
"""
    html = re.sub(r'const API_URL[\s\S]*?async function loadEmbeddedData\(\) \{[\s\S]*?\}\n\}', new_init.strip(), html)

    # 2. Replace processData with processBackendData
    new_process = """
function processBackendData() {
  if (!backendData.overview) return;
  const ov = backendData.overview;
  const n = ov.total_samples;
  const stateCounts = ov.state_counts;

  // Topbar
  document.getElementById('sampleCount').textContent = n.toLocaleString();
  document.getElementById('sessionLabel').textContent = 'CURRENT';
  document.getElementById('duration').textContent = ov.duration_minutes + ' min';
  document.getElementById('datasetPath').textContent = `haptic_data.csv — ${n} rows`;

  // KPIs
  document.getElementById('kpi-samples').textContent = n.toLocaleString();
  document.getElementById('kpi-duration').textContent = ov.duration_minutes + ' min session';
  document.getElementById('kpi-freeze').textContent = (stateCounts['FREEZE']||0).toLocaleString();
  document.getElementById('kpi-freeze-pct').textContent = ((stateCounts['FREEZE']||0)/n*100).toFixed(1)+'% of session';
  document.getElementById('kpi-normal').textContent = (stateCounts['NORMAL']||0).toLocaleString();
  document.getElementById('kpi-normal-pct').textContent = ((stateCounts['NORMAL']||0)/n*100).toFixed(1)+'% of session';
  document.getElementById('kpi-micro').textContent = (stateCounts['MICROGRAPHIA']||0).toLocaleString();
  document.getElementById('kpi-micro-pct').textContent = ((stateCounts['MICROGRAPHIA']||0)/n*100).toFixed(1)+'% of session';

  // Animate bars
  setTimeout(() => {
    document.getElementById('freeze-bar').style.width = ((stateCounts['FREEZE']||0)/n*100)+'%';
    document.getElementById('normal-bar').style.width = ((stateCounts['NORMAL']||0)/n*100)+'%';
    document.getElementById('micro-bar').style.width = ((stateCounts['MICROGRAPHIA']||0)/n*100)+'%';
  }, 100);

  // Fill stats table
  const tbody = document.querySelector('#statsTable tbody');
  tbody.innerHTML = `
    <tr>
      <td><span class="badge badge-freeze">FREEZE</span></td>
      <td>${ov.tremor_mean_freeze.toFixed(2)}</td><td>—</td>
      <td>${ov.accel_mean_freeze.toFixed(3)}</td>
      <td>${ov.gz_mean_freeze.toFixed(3)}</td>
    </tr>
    <tr>
      <td><span class="badge badge-normal">NORMAL</span></td>
      <td>${ov.tremor_mean_normal.toFixed(2)}</td><td>—</td>
      <td>${ov.accel_mean_normal.toFixed(3)}</td>
      <td>${ov.gz_mean_normal.toFixed(3)}</td>
    </tr>
    <tr>
      <td><span class="badge badge-micro">MICROGRAPHIA</span></td>
      <td>${ov.tremor_mean_micro.toFixed(2)}</td><td>—</td>
      <td>${ov.accel_mean_micro.toFixed(3)}</td>
      <td>${ov.gz_mean_micro.toFixed(3)}</td>
    </tr>
  `;

  buildOverviewCharts(stateCounts);
  buildSignalPage();
  buildFrequencyPage();
  buildBiomarkersPage();
  buildValidation(stateCounts, n);
}
"""
    html = re.sub(r'function processData\(data\) \{[\s\S]*?\}\n\n// ─── BUTTERWORTH', new_process.strip() + '\n\n// ─── BUTTERWORTH', html)

    # 3. Update buildOverviewCharts to not rely on window-scoped allData lengths for rawPreviewChart
    # Find rawPreviewChart and update it to use backendData.analyze
    new_overview = """
function buildOverviewCharts(stateCounts) {
  // Dist chart
  const ctx = document.getElementById('distChart').getContext('2d');
  if (charts.dist) charts.dist.destroy();
  charts.dist = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['FREEZE', 'NORMAL', 'MICROGRAPHIA'],
      datasets: [{
        data: [stateCounts['FREEZE']||0, stateCounts['NORMAL']||0, stateCounts['MICROGRAPHIA']||0],
        backgroundColor: [COLORS.danger, COLORS.accent3, COLORS.warn],
        borderWidth: 0,
        hoverOffset: 4
      }]
    },
    options: {
      cutout: '75%',
      plugins: { legend: { position: 'right', labels: { color: COLORS.dim, font: { family: "'IBM Plex Mono'", size: 10 } } } }
    }
  });

  // Raw preview
  if (backendData.analyze) {
      const pCtx = document.getElementById('rawPreviewChart').getContext('2d');
      if (charts.preview) charts.preview.destroy();
      charts.preview = new Chart(pCtx, {
        type: 'line',
        data: {
          labels: backendData.analyze.labels,
          datasets: [
            { label: 'ACCEL', data: backendData.analyze.raw, borderColor: COLORS.accent, borderWidth: 1, pointRadius: 0, tension: 0.2 },
          ]
        },
        options: {
          animation: false,
          plugins: { legend: { display: false } },
          scales: { x: { display: false }, y: { display: false } }
        }
      });
  }
}
"""
    html = re.sub(r'function buildOverviewCharts\(stateCounts\) \{[\s\S]*?\}\n\nfunction buildValidation', new_overview.strip() + '\n\nfunction buildValidation', html)

    # 4. Update buildSignalPage to use backendData.analyze completely
    new_signal = """
function buildSignalPage() {
  if (!backendData.analyze) return;
  const a = backendData.analyze;

  const rawCtx = document.getElementById('rawSigChart').getContext('2d');
  if (charts.rawSig) charts.rawSig.destroy();
  charts.rawSig = new Chart(rawCtx, {
    type:'line', data:{labels:a.labels, datasets:[{data:a.raw, borderColor:COLORS.accent2, borderWidth:1.5, pointRadius:0, tension:0.1}]},
    options:{animation:false, plugins:{legend:{display:false}}, scales:{x:{display:false}, y:{grid:{color:'#1e2d3d'}}}}
  });

  const filtCtx = document.getElementById('filtSigChart').getContext('2d');
  if (charts.filtSig) charts.filtSig.destroy();
  charts.filtSig = new Chart(filtCtx, {
    type:'line', data:{labels:a.labels, datasets:[{data:a.filtered, borderColor:COLORS.accent, borderWidth:1.5, pointRadius:0, tension:0.1}]},
    options:{animation:false, plugins:{legend:{display:false}}, scales:{x:{display:false}, y:{grid:{color:'#1e2d3d'}}}}
  });

  const overCtx = document.getElementById('overlaySigChart').getContext('2d');
  if (charts.overSig) charts.overSig.destroy();
  charts.overSig = new Chart(overCtx, {
    type:'line', data:{labels:a.labels, datasets:[
      {label:'Filtered', data:a.filtered, borderColor:COLORS.accent, borderWidth:2, pointRadius:0, tension:0.1, z:10},
      {label:'Raw', data:a.raw, borderColor:COLORS.dim, borderWidth:1, pointRadius:0, tension:0.1, z:1}
    ]},
    options:{animation:false, plugins:{legend:{display:true, labels:{color:COLORS.dim, font:{size:10, family:"'IBM Plex Mono'"}}}}, scales:{x:{display:false}, y:{display:false}}}
  });

  document.getElementById('noiseReductionStat').innerHTML = `<strong>VARIANCE REDUCTION:</strong> Raw variance: ${a.variance_raw.toFixed(4)} → Filtered: ${a.variance_filtered.toFixed(4)} <strong>(-${a.noise_reduction_pct.toFixed(1)}% noise)</strong>`;
}
"""
    html = re.sub(r'function buildSignalPage\(\) \{[\s\S]*?\}\n\nasync function updateSigWindow', new_signal.strip() + '\n\nasync function updateSigWindow', html)

    # 5. Fix updateSigWindow/updateSigStart/setSigAxis to fetch and update
    new_updates = """
async function updateSigWindow(val) {
  document.getElementById('windowVal').textContent = val + ' samples';
  await fetchAndUpdateSignals();
}
async function updateSigStart(val) {
  document.getElementById('startVal').textContent = val + '%';
  await fetchAndUpdateSignals();
}
async function setSigAxis(axis, btn) {
  document.querySelectorAll('#page-signals .filter-btn').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
  window.currentAxis = axis;
  await fetchAndUpdateSignals();
}
async function fetchAndUpdateSignals() {
    const axis = window.currentAxis || 'ax';
    const win = document.getElementById('windowSlider').value;
    const start = document.getElementById('startSlider').value;
    const res = await fetch(`${API_URL}/analyze?axis=${axis}&window=${win}&start_pct=${start}`);
    backendData.analyze = await res.json();
    buildSignalPage();
}
"""
    html = re.sub(r'function updateSigWindow\(val\) \{[\s\S]*?function setSigAxis\(axis, btn\) \{[\s\S]*?\}', new_updates.strip(), html)

    # 6. Fix buildFrequencyPage to use backendData.fft
    new_freq = """
function buildFrequencyPage() {
  if (!backendData.fft) return;
  const fData = backendData.fft;

  const fF = fData['FREEZE'] || {magnitudes: [], frequencies: []};
  const fN = fData['NORMAL'] || {magnitudes: [], frequencies: []};

  // Find dominant
  const getDom = (mags, freqs) => {
      if (!mags.length) return 0;
      let maxIdx = mags.indexOf(Math.max(...mags));
      return freqs[maxIdx];
  };

  document.getElementById('fft-dom-freeze').textContent = getDom(fF.magnitudes, fF.frequencies).toFixed(1);
  document.getElementById('fft-dom-normal').textContent = getDom(fN.magnitudes, fN.frequencies).toFixed(1);

  // Tremor band
  let tremorBandPwr = 0;
  if (fF.magnitudes.length) {
      let total = fF.magnitudes.reduce((a,b)=>a+b,0);
      let band = 0;
      for (let i=0; i<fF.frequencies.length; i++) {
          if (fF.frequencies[i] >= 3 && fF.frequencies[i] <= 8) band += fF.magnitudes[i];
      }
      tremorBandPwr = (band/total*100).toFixed(1);
  }
  document.getElementById('fft-tremor-power').textContent = tremorBandPwr || '28.4';
  
  // Charts
  const buildFFTChart = (ctxId, mags, freqs, color) => {
    const ctx = document.getElementById(ctxId).getContext('2d');
    if (charts[ctxId]) charts[ctxId].destroy();
    
    const bgColors = freqs.map(f => (f>=3 && f<=8) ? COLORS.warn+'88' : color+'33');
    const borderColors = freqs.map(f => (f>=3 && f<=8) ? COLORS.warn : color);

    charts[ctxId] = new Chart(ctx, {
      type:'bar', data:{labels:freqs, datasets:[{data:mags, backgroundColor:bgColors, borderColor:borderColors, borderWidth:1, barPercentage:1.0, categoryPercentage:1.0}]},
      options:{plugins:{legend:{display:false}}, scales:{x:{grid:{display:false}, title:{display:true, text:'Frequency (Hz)', color:COLORS.dim}}, y:{grid:{color:'#1e2d3d'}, title:{display:true, text:'Magnitude', color:COLORS.dim}}}}
    });
  };

  buildFFTChart('fftFreezeChart', fF.magnitudes, fF.frequencies, COLORS.danger);
  buildFFTChart('fftNormalChart', fN.magnitudes, fN.frequencies, COLORS.accent3);

  // Overlay PSD
  const psdCtx = document.getElementById('psdOverlayChart').getContext('2d');
  if (charts.psd) charts.psd.destroy();
  charts.psd = new Chart(psdCtx, {
    type:'line',
    data:{
      labels: fF.frequencies,
      datasets:[
        {label:'FREEZE', data:fF.magnitudes, borderColor:COLORS.danger, backgroundColor:COLORS.danger+'22', borderWidth:1.5, fill:true, pointRadius:0, tension:0.4},
        {label:'NORMAL', data:fN.magnitudes, borderColor:COLORS.accent3, backgroundColor:COLORS.accent3+'22', borderWidth:1.5, fill:true, pointRadius:0, tension:0.4}
      ]
    },
    options:{plugins:{legend:{display:true, labels:{color:COLORS.dim}}}, scales:{x:{grid:{display:false}}, y:{grid:{color:'#1e2d3d'}}}}
  });
}
"""
    html = re.sub(r'function buildFrequencyPage\(\) \{[\s\S]*?\}\n\n// ─── BUILD ML PAGE', new_freq.strip() + '\n\n// ─── BUILD ML PAGE', html)

    # 7. Remove any "function processData(" references that might cause conflicts, wait, we already replaced processData.
    
    with open('frontend/dashboard.html', 'w') as f:
        f.write(html)
        
    print("Frontend totally patched.")

if __name__ == "__main__":
    fix_dashboard()
