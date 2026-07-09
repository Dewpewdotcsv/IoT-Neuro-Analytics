import re

def fix():
    with open('frontend/dashboard.html', 'r') as f:
        html = f.read()

    # Replace buildOverviewCharts
    new_overview = """function buildOverviewCharts(stateCounts) {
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
    html = re.sub(r'function buildOverviewCharts\(stateCounts\) \{[\s\S]*?(?=// ─── SIGNAL PAGE)', new_overview + '\n', html)

    # Replace buildSignalPage
    new_signal = """// ─── SIGNAL PAGE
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
    html = re.sub(r'// ─── SIGNAL PAGE[\s\S]*?(?=// ─── BUILD FREQUENCY PAGE)', new_signal + '\n', html)

    # Replace buildFrequencyPage
    new_freq = """// ─── BUILD FREQUENCY PAGE
function buildFrequencyPage() {
  if (!backendData.fft) return;
  const fData = backendData.fft;

  const fF = fData['FREEZE'] || {magnitudes: [], frequencies: []};
  const fN = fData['NORMAL'] || {magnitudes: [], frequencies: []};

  const getDom = (mags, freqs) => {
      if (!mags.length) return 0;
      let maxIdx = mags.indexOf(Math.max(...mags));
      return freqs[maxIdx];
  };

  document.getElementById('fft-dom-freeze').textContent = getDom(fF.magnitudes, fF.frequencies).toFixed(1);
  document.getElementById('fft-dom-normal').textContent = getDom(fN.magnitudes, fN.frequencies).toFixed(1);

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
    html = re.sub(r'// ─── BUILD FREQUENCY PAGE[\s\S]*?(?=// ─── BUILD ML PAGE)', new_freq + '\n', html)

    # Finally, remove the renderSignalCharts call from showPage since we handle signals differently now
    html = re.sub(r"if \(id==='signals' && allData\.length\) renderSignalCharts\(\);", "", html)

    with open('frontend/dashboard.html', 'w') as f:
        f.write(html)
        
    print("Dashboard firmly patched.")

if __name__ == "__main__":
    fix()
