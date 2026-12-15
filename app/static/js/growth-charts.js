(function(){
  const POPUP_ID = 'growth-popup';

  // Tablas oficiales OMS Child Growth Standards (19 nodos 0..60 meses, 5 curvas percentiles P3, P15, P50, P85, P97)
  // Generadas desde los parámetros LMS oficiales de app/pediatria/services/growth_oms.py (Auditoría 4 §2.1).
  const months = [0,1,2,3,4,5,6,9,12,15,18,21,24,30,36,42,48,54,60];
  const ref = {
    boy: {
      weightForAge: {
        P3:  [2.51,3.43,4.35,5.05,5.60,6.05,6.42,7.23,7.84,8.37,8.87,9.35,9.82,10.74,11.50,12.24,13.00,13.74,14.47],
        P15: [2.87,3.88,4.88,5.62,6.21,6.68,7.08,7.94,8.61,9.19,9.74,10.27,10.79,11.82,12.67,13.50,14.36,15.20,16.03],
        P50: [3.35,4.47,5.57,6.38,7.00,7.51,7.93,8.90,9.65,10.31,10.94,11.55,12.15,13.34,14.34,15.32,16.34,17.34,18.34],
        P85: [3.87,5.12,6.33,7.21,7.89,8.44,8.90,9.98,10.82,11.57,12.29,13.00,13.70,15.09,16.29,17.46,18.69,19.93,21.17],
        P97: [4.32,5.69,6.99,7.94,8.67,9.26,9.76,10.94,11.88,12.71,13.53,14.33,15.13,16.74,18.14,19.51,20.98,22.47,23.98],
      },
      weightForLength: {
        length: [45,50,55,60,65,70,75,80,85,90,95,100,105,110],
        P3:  [2.06,2.83,3.86,5.07,6.25,7.28,8.22,9.12,10.08,11.08,12.07,13.16,14.39,15.77],
        P15: [2.22,3.05,4.16,5.45,6.70,7.80,8.81,9.78,10.80,11.87,12.95,14.13,15.47,16.99],
        P50: [2.44,3.35,4.55,5.93,7.27,8.46,9.55,10.59,11.70,12.86,14.04,15.34,16.82,18.51],
        P85: [2.69,3.69,4.99,6.48,7.92,9.21,10.39,11.52,12.72,13.99,15.29,16.73,18.39,20.30],
        P97: [2.91,3.99,5.39,6.97,8.50,9.87,11.13,12.34,13.63,15.00,16.41,17.98,19.81,21.94],
      }
    },
    girl: {
      weightForAge: {
        P3:  [2.44,3.20,3.96,4.54,5.01,5.39,5.71,6.44,7.00,7.50,7.98,8.45,8.92,9.84,10.67,11.48,12.26,13.02,13.75],
        P15: [2.80,3.62,4.46,5.10,5.62,6.04,6.40,7.21,7.84,8.40,8.94,9.48,10.01,11.06,12.02,12.96,13.86,14.75,15.63],
        P50: [3.23,4.19,5.13,5.85,6.42,6.90,7.30,8.23,8.95,9.60,10.23,10.85,11.48,12.71,13.85,14.98,16.07,17.15,18.22],
        P85: [3.71,4.82,5.90,6.73,7.40,7.95,8.42,9.50,10.36,11.14,11.90,12.66,13.43,14.95,16.38,17.82,19.24,20.68,22.12],
        P97: [4.13,5.39,6.61,7.54,8.30,8.94,9.48,10.72,11.73,12.66,13.57,14.48,15.41,17.27,19.04,20.87,22.71,24.62,26.57],
      },
      weightForLength: {
        length: [45,50,55,60,65,70,75,80,85,90,95,100,105,110],
        P3:  [2.09,2.87,3.84,4.91,5.96,6.91,7.78,8.63,9.56,10.58,11.63,12.75,13.99,15.38],
        P15: [2.25,3.10,4.14,5.29,6.41,7.44,8.37,9.28,10.28,11.39,12.52,13.74,15.09,16.63],
        P50: [2.46,3.40,4.54,5.79,7.01,8.13,9.15,10.14,11.25,12.46,13.72,15.08,16.60,18.33],
        P85: [2.71,3.74,4.99,6.37,7.71,8.94,10.06,11.15,12.37,13.72,15.12,16.64,18.38,20.38],
        P97: [2.93,4.04,5.41,6.89,8.33,9.66,10.87,12.05,13.38,14.84,16.38,18.06,20.00,22.25],
      }
    }
  };

  // Distribución normal estándar acumulada Φ(z) × 100 para estimar percentil continuo sin extrapolación lineal falsa
  function normalCdfPct(z){
    const clamped = Math.max(-4.5, Math.min(4.5, z));
    const sign = clamped < 0 ? -1 : 1;
    const x = Math.abs(clamped) / Math.SQRT2;
    const t = 1.0 / (1.0 + 0.3275911 * x);
    const erf = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
    return 0.5 * (1.0 + sign * erf) * 100.0;
  }

  function estimateOmsPercentileFromAnchors(val, p3, p15, p50, p85, p97){
    // Z-scores oficiales OMS: P3=-1.8808, P15=-1.0364, P50=0, P85=+1.0364, P97=+1.8808
    let z = 0;
    if(val <= p50){
      if(val >= p15 && p50 > p15){
        z = -1.03643 * ((p50 - val) / (p50 - p15));
      } else if(p15 > p3){
        z = -1.03643 - 0.84436 * ((p15 - val) / (p15 - p3));
      }
    } else {
      if(val <= p85 && p85 > p50){
        z = 1.03643 * ((val - p50) / (p85 - p50));
      } else if(p97 > p85){
        z = 1.03643 + 0.84436 * ((val - p85) / (p97 - p85));
      }
    }
    return Math.max(0.1, Math.min(99.9, normalCdfPct(z)));
  }

  function ensureOverlay(){
    let el = document.getElementById(POPUP_ID);
    if(!el){
      el = document.createElement('div');
      el.id = POPUP_ID;
      document.body.appendChild(el);
    }
    el.className = '';
    el.innerHTML = '';
    el.style.display = '';
    // apply base overlay styles via CSS id selector
    return el;
  }

  function computeAgeInMonths(input){
    if(input == null) return null;
    if(typeof input === 'number') return input;
    // If input is numeric-like string
    const num = parseFloat(input);
    if(!isNaN(num)) return num;
    // try patterns like "2 años 3 meses" or "18 meses"
    const yrs = /([0-9]+)\s*a(ño|ños)/i.exec(input || '');
    const mos = /([0-9]+)\s*m(es|eses)/i.exec(input || '');
    const dias = /([0-9]+)\s*d(ia|ías)/i.exec(input || '');
    const y = yrs ? parseInt(yrs[1],10) : 0;
    const m = mos ? parseInt(mos[1],10) : 0;
    const d = dias ? parseInt(dias[1],10) : 0;
    const total = y*12 + m + (d/30);
    return isNaN(total) ? null : total;
  }

  // Normalize weight to kilograms.
  // Rules:
  // - If value is a 4-digit integer (e.g., 2400, 3500), interpret as grams and convert to kg without rounding.
  // - If value is a decimal like 2.5, or a small integer (e.g., 3, 12), assume it's already in kg.
  function normalizeWeightKg(value){
    if(value == null) return NaN;

    // Numeric values: apply grams heuristic only by magnitude.
    if(typeof value === 'number'){
      const vNum = value;
      if(!isFinite(vNum)) return NaN;
      if(Number.isInteger(vNum) && vNum >= 300 && vNum < 10000) return vNum / 1000;
      return vNum;
    }

    // String values: must be careful with mixed units like "3.5kg o 3500g".
    // Strategy:
    // 1) If 'kg' appears, treat the value as kilograms (even if 'g' also appears later).
    // 2) Else if grams unit appears, treat as grams, with support for thousand separators like '3.500g' => 3500g.
    // 3) Else fallback by magnitude.
    let raw = String(value).trim().toLowerCase();
    if(!raw) return NaN;
    const compact = raw.replace(/\s+/g, '');
    const hasKg = /kg\b/.test(compact);
    const hasGramUnit = (!hasKg) && (/(^|[^a-z])g\b/.test(compact) || /gram/.test(compact));

    function pickNumberTokenAround(unitRegex){
      // Prefer the number immediately before the unit (e.g. '3.5kg', '3500g')
      const m = raw.match(new RegExp('([-+]?\\d[\\d.,]*)\\s*' + unitRegex.source));
      if(m && m[1]) return m[1];
      const any = raw.match(/[-+]?\d[\d.,]*/);
      return any ? any[0] : null;
    }

    if(hasKg){
      const token = pickNumberTokenAround(/kg\b/);
      if(!token) return NaN;
      const num = parseFloat(token.replace(/,/g,'.'));
      return isFinite(num) ? num : NaN;
    }

    if(hasGramUnit){
      const token = pickNumberTokenAround(/g\b/);
      if(!token) return NaN;
      let t = token.replace(/,/g,'.');
      // thousand separators for grams: 3.500 -> 3500
      if(/^\d{1,3}(?:\.\d{3})+$/.test(t)){
        t = t.replace(/\./g,'');
      }
      const num = parseFloat(t);
      if(!isFinite(num)) return NaN;
      // If it's a plausible grams magnitude, convert; otherwise treat as kg (typo unit).
      if(num >= 300) return num / 1000;
      return num; // e.g. '3.5 g' is almost certainly meant as kg in this app
    }

    // Fallback: parse first number and apply magnitude heuristics
    const v = parseFloat(raw.replace(/,/g,'.'));
    if(!isFinite(v)) return NaN;
    if(Number.isInteger(v) && v >= 300 && v < 10000) return v / 1000;
    return v;
  }

  // Normalizar longitud a centímetros. Soporta formatos:
  // "62", "62 cm", "0.62 m", "0,62 m". Si es en metros y <10 se convierte a cm.
  function normalizeHeightCm(value){
    if(value == null) return NaN;
    let raw = String(value).trim().toLowerCase();
    raw = raw.replace(/,/g,'.');
    let num = parseFloat(raw);
    if(!isFinite(num)) return NaN;
    // Si contiene 'm' y no 'cm' y el número es menor a 10 asumimos metros -> cm
    if(/m/.test(raw) && !/cm/.test(raw) && num < 10){
      num = num * 100;
    }
    return num;
  }

  function ensureChartLoaded(){
    return new Promise((resolve)=>{
      if(window.Chart){ return resolve(true); }
      const cdn = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js';
      const s = document.createElement('script');
      s.src = cdn; s.async = true; s.onload = ()=> resolve(true); s.onerror = ()=> resolve(false);
      document.head.appendChild(s);
    });
  }

  function buildModalHTML(gender){
    const g = (gender||'').toLowerCase();
    const isGirl = g.includes('fem');
    const label = isGirl ? 'Niña' : 'Niño';
    // Light background tint + accent border for readability
    const bg = isGirl ? '#F6EEFB' : '#EAF6EA';
    const accent = isGirl ? '#6A1B9A' : '#2e7d32';
    return `
    <div class="growth-popup-content" style="background:${bg}; border-top:6px solid ${accent};">
      <button class="growth-popup-close" aria-label="Cerrar">&times;</button>
      <h3 style="margin:0 0 8px; color:${accent}; font-weight:700;">Tablas de Crecimiento (OMS) — ${label}</h3>
      <div class="growth-tabs">
        <button type="button" data-tab="wfa" class="active">Peso para edad</button>
        <button type="button" data-tab="wfl">Peso para longitud</button>
      </div>
      <div class="growth-legend">Líneas rojas: percentiles (P3, P50, P97). Punto verde/morado: paciente.</div>
      <div id="growth-canvas-wrap" style="width:100%; max-width:940px; margin:0 auto; height:420px;">
        <canvas id="growth-canvas"></canvas>
      </div>
    </div>`;
  }

  function colorByGender(gender){
    const g = (gender||'').toLowerCase();
    return g.includes('fem') ? { point:'#6A1B9A', line:'#6A1B9A' } : { point:'#2e7d32', line:'#2e7d32' };
  }

  function pickRefs(gender){
    const g = (gender||'').toLowerCase();
    return g.includes('fem') ? ref.girl : ref.boy;
  }

  function getGrowthTooltipEl(){
    let el = document.getElementById('growth-chart-tooltip');
    if(!el){
      el = document.createElement('div');
      el.id = 'growth-chart-tooltip';
      el.style.position = 'fixed';
      el.style.pointerEvents = 'none';
      el.style.zIndex = '99999';
      el.style.background = '#ffffff';
      el.style.border = '2px solid #10b981';
      el.style.color = '#000000';
      el.style.padding = '8px 10px';
      el.style.borderRadius = '8px';
      el.style.boxShadow = '0 8px 18px rgba(0,0,0,0.2)';
      el.style.fontSize = '13px';
      el.style.fontWeight = '600';
      el.style.whiteSpace = 'nowrap';
      el.style.opacity = '0';
      el.style.transform = 'translate(-50%, calc(-100% - 10px))';
      document.body.appendChild(el);
    }
    return el;
  }

  function hideGrowthTooltip(){
    const el = document.getElementById('growth-chart-tooltip');
    if(el){
      el.style.opacity = '0';
    }
  }

  function externalGrowthTooltip(context){
    const chart = context.chart;
    const tooltip = context.tooltip;
    const el = getGrowthTooltipEl();

    if(!tooltip || tooltip.opacity === 0 || !tooltip.dataPoints || !tooltip.dataPoints.length){
      hideGrowthTooltip();
      return;
    }

    const dp = tooltip.dataPoints[0];
    const dsLabel = (dp && dp.dataset && dp.dataset.label) ? dp.dataset.label : '';
    const allowed = dsLabel === 'Paciente' || dsLabel === 'Historia (peso)' || dsLabel === 'Historia (peso/long)';
    if(!allowed){
      hideGrowthTooltip();
      return;
    }

    const x = dp.parsed && typeof dp.parsed.x === 'number' ? dp.parsed.x : NaN;
    const y = dp.parsed && typeof dp.parsed.y === 'number' ? dp.parsed.y : NaN;
    const mode = chart && chart.$growthMode ? chart.$growthMode : 'wfa';
    if(mode === 'wfl'){
      el.textContent = `(Peso: ${isFinite(y) ? y.toFixed(2) : '-'} - Longitud: ${isFinite(x) ? x.toFixed(1) : '-'})`;
    } else {
      el.textContent = `(peso: ${isFinite(y) ? y.toFixed(2) : '-'} - edad: ${isFinite(x) ? x.toFixed(1) : '-'})`;
    }

    const pos = chart.canvas.getBoundingClientRect();
    const left = pos.left + window.pageXOffset + tooltip.caretX;
    const top = pos.top + window.pageYOffset + tooltip.caretY;

    el.style.left = `${left}px`;
    el.style.top = `${top}px`;
    el.style.opacity = '1';
  }

  function renderChart(ctx, mode, gender, patient){
    const palette = colorByGender(gender);
    const refs = pickRefs(gender);
    let config;
    let computedPercentile = null; // store for legend update
    // Pequena aproximación para inversa de la normal estándar (para z-score).
    function invNorm(p){
      // p en (0,1). Utiliza aproximación de Peter John Acklam.
      const a=[-3.969683028665376e+01,2.209460984245205e+02,-2.759285104469687e+02,1.383577518672690e+02,-3.066479806614716e+01,2.506628277459239e+00];
      const b=[-5.447609879822406e+01,1.615858368580409e+02,-1.556989798598866e+02,6.680131188771972e+01,-1.328068155288572e+01];
      const c=[-7.784894002430293e-03,-3.223964580411365e-01,-2.400758277161838e+00,-2.549732539343734e+00,4.374664141464968e+00,2.938163982698783e+00];
      const d=[7.784695709041462e-03,3.224671290700398e-01,2.445134137142996e+00,3.754408661907416e+00];
      const plow=0.02425, phigh=1-plow;
      if(p<=0) return -Infinity; if(p>=1) return Infinity;
      let q,r,x;
      if(p<plow){
        q=Math.sqrt(-2*Math.log(p));
        x=((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5];
        x/=(((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1;
      } else if(p>phigh){
        q=Math.sqrt(-2*Math.log(1-p));
        x=-((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q-c[5];
        x/=(((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1;
      } else {
        q=p-0.5; r=q*q; x=((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5]; x*=q; x/=((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1;
      }
      // Corrección de Halley
      const e=0.5*(1+erf(x/Math.SQRT2))-p; // pero no tenemos erf nativa; sustituimos por aproximación rápida
      return x; // (error suficientemente pequeño para el tooltip)
    }
    // historical points: expect patient.history = [{ageMonths, weight, height}]
  // Coerce history: tolerate strings and convert to numeric kg/cm; drop invalids
  function coerceHistory(arr){
    if(!Array.isArray(arr)) return [];
    return arr.map(h => {
      const age = typeof h.ageMonths==='number' ? h.ageMonths : parseFloat(h.ageMonths);
      const w = normalizeWeightKg(h.weight);
      const ht = normalizeHeightCm(h.height);
      return { ageMonths: age, weight: w, height: ht };
    }).filter(h => typeof h.ageMonths==='number' && !isNaN(h.ageMonths));
  }
  const history = coerceHistory(patient.history);
  const validHistory = history.filter(h => isFinite(h.weight) && h.weight > 0);
    // sort by age / length
    history.sort((a,b)=> a.ageMonths - b.ageMonths);
    const lineColor = palette.line;
    if(mode==='wfa'){
  const ageM = computeAgeInMonths(patient.ageAtDate);
  let weightKg = normalizeWeightKg(patient.weight);
  // En la vista new-consultation-control a veces no hay peso en el formulario todavía; toma el último del historial
  if((patient && patient.context)==='new_consultation_control'){
    if(!isFinite(weightKg) || weightKg <= 0){
      const last = validHistory.slice().sort((a,b)=> a.ageMonths - b.ageMonths).pop();
      if(last && isFinite(last.weight)) weightKg = last.weight;
    }
  }
  const pt = (ageM!=null && isFinite(weightKg)) ? [{x:ageM, y:weightKg}] : [];
  const histPts = validHistory.map(h=> ({x:h.ageMonths, y:h.weight}));
      // Dynamic X range based on history + current point (min 12 months viewport)
      let xMin = 0, xMax = 60;
      if(histPts.length || pt.length){
        const xs = [...histPts.map(p=>p.x), ...pt.map(p=>p.x)];
        const min = Math.min(...xs);
        const max = Math.max(...xs);
        const pad = 2;
        xMin = Math.max(0, Math.floor(min - pad));
        const span = Math.max(12, Math.ceil((max - min) + 2*pad));
        xMax = Math.min(60, Math.max(xMin + span, Math.ceil(max + pad)));
      }
      // Percentile interpolation for weight-for-age using WHO 5-anchor Z-score CDF
      if(ageM!=null && isFinite(weightKg)){
        const mArr = months;
        let i = 0; while(i < mArr.length && mArr[i] < ageM) i++;
        let i1 = Math.max(0, i-1); let i2 = Math.min(mArr.length-1, i);
        const m1 = mArr[i1]; const m2 = mArr[i2];
        function interp(arr){
          if(m1===m2) return arr[i1];
          return arr[i1] + ( (arr[i2]-arr[i1]) * ( (ageM - m1) / (m2 - m1) ) );
        }
        const p3  = interp(refs.weightForAge.P3);
        const p15 = interp(refs.weightForAge.P15);
        const p50 = interp(refs.weightForAge.P50);
        const p85 = interp(refs.weightForAge.P85);
        const p97 = interp(refs.weightForAge.P97);
        computedPercentile = estimateOmsPercentileFromAnchors(weightKg, p3, p15, p50, p85, p97);
        if(computedPercentile!=null){ patient._percentileWFA = computedPercentile; }
      }
      // Calcular rango Y razonable basado en referencias y datos
      const refMinW = Math.min(...refs.weightForAge.P3);
      const refMaxW = Math.max(...refs.weightForAge.P97);
      const allW = [...histPts.map(p=>p.y), ...pt.map(p=>p.y), refMinW, refMaxW];
      let minW = Math.max(1.5, Math.floor(Math.min(...allW) - 1));
      let maxW = Math.ceil(Math.max(...allW) + 1);
      if(pt.length){
        const y = pt[0].y;
        if(y < minW) minW = Math.floor(y) - 1;
        if(y > maxW) maxW = Math.ceil(y) + 1;
      }
      if(minW < 0) minW = 0;
      config = {
        type:'scatter',
        data:{
          datasets:[
            {label:'P3',  data: months.map((_,i)=>({x:months[i], y:refs.weightForAge.P3[i]})),  borderColor:'#dc2626', pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P15', data: months.map((_,i)=>({x:months[i], y:refs.weightForAge.P15[i]})), borderColor:'#f59e0b', borderDash:[3,3], pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P50', data: months.map((_,i)=>({x:months[i], y:refs.weightForAge.P50[i]})), borderColor:'#16a34a', borderDash:[6,4], pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P85', data: months.map((_,i)=>({x:months[i], y:refs.weightForAge.P85[i]})), borderColor:'#f59e0b', borderDash:[3,3], pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P97', data: months.map((_,i)=>({x:months[i], y:refs.weightForAge.P97[i]})), borderColor:'#dc2626', pointRadius:0, showLine:true, tension:0.25, fill:false},
            ...(histPts.length ? [{label:'Historia (peso)', data: histPts, borderColor: lineColor, backgroundColor: lineColor, pointRadius:4, pointHitRadius:16, hoverRadius:8, showLine:true, tension:0.25, fill:false}] : []),
            {label:'Paciente', data: pt, backgroundColor: palette.point, borderColor:'#000', borderWidth:2, pointStyle:'circle', hitRadius:18, pointHitRadius:20, hoverRadius:14, pointRadius:(ctx)=>{ const t = Date.now(); return 7 + 2*Math.sin(t/400); }, order: 99}
          ]
        },
        options:{
          responsive:true,
          maintainAspectRatio:false,
          interaction:{
            mode:'nearest',
            intersect:true,
            axis:'xy'
          },
          scales:{
            x:{type:'linear', min:xMin, max:xMax, title:{display:true, text:'Edad (meses)'},
               ticks:{
                 // meses enteros en la grilla principal
                 stepSize: 1
               },
               grid:{ color:'rgba(0,0,0,0.06)'}
            },
            y:{type:'linear', min:minW, max:maxW, title:{display:true, text:'Peso (kg)'},
               ticks:{
                 stepSize: 1, // cada 1 kg
                 callback:(v)=> v % 1 === 0 ? v : v
               },
               grid:{ color:'rgba(0,0,0,0.06)'}
            }
          },
          plugins:{
            legend:{display:true},
            tooltip:{
              enabled:false,
              external: externalGrowthTooltip,
              filter:(item)=>{
                const label = (item && item.dataset && item.dataset.label) ? item.dataset.label : '';
                return label === 'Paciente' || label === 'Historia (peso)';
              },
              callbacks:{
                title:()=>'',
                label:(ctx)=>{
                  const dsLabel = ctx.dataset.label || '';
                  const x = ctx.parsed.x; const y = ctx.parsed.y;
                  if(dsLabel==='Paciente' || dsLabel==='Historia (peso)'){
                    return `(peso: ${y.toFixed(2)} - edad: ${x.toFixed(1)})`;
                  }
                  if(dsLabel.startsWith('P')) return `${dsLabel}: ${y.toFixed(2)} kg`;
                  return `${dsLabel} (${y.toFixed(2)} kg)`;
                }
              }
            }
          }
        }
      };
    } else {
      // Peso para longitud: eje X = Longitud (cm), eje Y = Peso (kg)
      const lengths = refs.weightForLength.length; // valores de longitud de referencia

      // Punto actual del paciente (x=longitud, y=peso)
      const weightKg = normalizeWeightKg(patient.weight);
      const heightCm = normalizeHeightCm(patient.height);
      const pt = (isFinite(heightCm) && isFinite(weightKg)) ? [{x:heightCm, y:weightKg}] : [];

      // Históricos (x=longitud, y=peso)
  const histLenPts = validHistory.filter(h=> !isNaN(h.height))
             .map(h=> ({x:h.height, y:h.weight}))
             .sort((a,b)=> a.x - b.x);

      // Cálculo de percentil (interpolando peso esperado para la longitud dada)
      // Usa heightCm normalizado para evitar errores cuando viene en metros o como string.
      if(isFinite(heightCm) && isFinite(weightKg)){
        const lenArr = lengths;
        let j = 0; while(j < lenArr.length && lenArr[j] < heightCm) j++;
        const j1 = Math.max(0, j-1); const j2 = Math.min(lenArr.length-1, j);
        const L1 = lenArr[j1]; const L2 = lenArr[j2];
        function interpWL(arr){
          if(L1===L2) return arr[j1];
          return arr[j1] + ((arr[j2]-arr[j1]) * ((heightCm - L1)/(L2 - L1)));
        }
        const p3  = interpWL(refs.weightForLength.P3);
        const p15 = interpWL(refs.weightForLength.P15);
        const p50 = interpWL(refs.weightForLength.P50);
        const p85 = interpWL(refs.weightForLength.P85);
        const p97 = interpWL(refs.weightForLength.P97);
        computedPercentile = estimateOmsPercentileFromAnchors(weightKg, p3, p15, p50, p85, p97);
        if(computedPercentile!=null){ patient._percentileWFL = computedPercentile; }
      }

      // Curvas de referencia OMS (x=longitud, y=peso en P3, P15, P50, P85, P97)
      const p3Curve  = lengths.map((L,i)=> ({x: L, y: refs.weightForLength.P3[i]}));
      const p15Curve = lengths.map((L,i)=> ({x: L, y: refs.weightForLength.P15[i]}));
      const p50Curve = lengths.map((L,i)=> ({x: L, y: refs.weightForLength.P50[i]}));
      const p85Curve = lengths.map((L,i)=> ({x: L, y: refs.weightForLength.P85[i]}));
      const p97Curve = lengths.map((L,i)=> ({x: L, y: refs.weightForLength.P97[i]}));

  // Rango de ejes dinámico para longitud (centrado en datos reales)
  // Construir arreglo con pesos de referencia + punto actual (si existe)
  const allWeights = refs.weightForLength.P97
    .concat(refs.weightForLength.P3, refs.weightForLength.P50, pt.map(p=>p.y));
  const allLenData = [...lengths, ...histLenPts.map(p=>p.x), ...pt.map(p=>p.x)];
  let minL = Math.min(...allLenData);
  let maxL = Math.max(...allLenData);
  const padL = 1.5;
  minL = Math.floor(minL - padL);
  maxL = Math.ceil(maxL + padL);
  // Alinear a múltiplos de 5 cm para la grilla
  function roundDown5(x){ return Math.floor(x/5)*5; }
  function roundUp5(x){ return Math.ceil(x/5)*5; }
  minL = roundDown5(minL);
  maxL = roundUp5(maxL);
  let minW = Math.min(...allWeights) - 0.5;
  let maxW = Math.max(...allWeights) + 0.5;
  if(pt.length){
    const y = pt[0].y;
    if(y < minW) minW = y - 1;
    if(y > maxW) maxW = y + 1;
  }
  if(minW < 0) minW = 0;

      config = {
        type:'scatter',
        data:{
          datasets:[
            {label:'P3',  data: p3Curve,  borderColor:'#dc2626', pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P15', data: p15Curve, borderColor:'#f59e0b', borderDash:[3,3], pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P50', data: p50Curve, borderColor:'#16a34a', borderDash:[6,4], pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P85', data: p85Curve, borderColor:'#f59e0b', borderDash:[3,3], pointRadius:0, showLine:true, tension:0.25, fill:false},
            {label:'P97', data: p97Curve, borderColor:'#dc2626', pointRadius:0, showLine:true, tension:0.25, fill:false},
            ...(histLenPts.length ? [{
              label:'Historia (peso/long)',
              data: histLenPts, // puntos previos longitud/peso
              borderColor: lineColor,
              backgroundColor: lineColor,
              pointRadius:4,
              pointHitRadius:16,
              hoverRadius:8,
              showLine:true, // conecta puntos históricos
              tension:0.25,
              fill:false
            }] : []),
            { // Punto actual longitud/peso
              label:'Paciente',
              data: pt,
              backgroundColor: palette.point,
              borderColor:'#0f172a',
              borderWidth:2,
              hitRadius:18,
              pointHitRadius:20,
              hoverRadius:14,
              pointRadius:(ctx)=>{ const t = Date.now(); return 7 + 2*Math.sin(t/400); },
              order: 99
            }
          ]
        },
        options:{
          responsive:true,
          maintainAspectRatio:false,
          interaction:{
            mode:'nearest',
            intersect:true,
            axis:'xy'
          },
          scales:{
            x:{type:'linear', min:minL, max:maxL, title:{display:true, text:'Longitud (cm)'},
               ticks:{ stepSize:5 }, grid:{ color:'rgba(0,0,0,0.06)'} },
            y:{type:'linear', min:minW, max:maxW, title:{display:true, text:'Peso (kg)'},
               ticks:{ stepSize:1 }, grid:{ color:'rgba(0,0,0,0.06)'} }
          },
          plugins:{
            legend:{display:true},
            tooltip:{
              enabled:false,
              external: externalGrowthTooltip,
              filter:(item)=>{
                const label = (item && item.dataset && item.dataset.label) ? item.dataset.label : '';
                return label === 'Paciente' || label === 'Historia (peso/long)';
              },
              callbacks:{
                title:()=>'',
                label:(ctx)=>{
                  const dsLabel = ctx.dataset.label || '';
                  const x = ctx.parsed.x; const y = ctx.parsed.y;
                  if(dsLabel==='Paciente' || dsLabel==='Historia (peso/long)'){
                    return `(Peso: ${y.toFixed(2)} - Longitud: ${x.toFixed(1)})`;
                  }
                  if(dsLabel.startsWith('P')) return `${dsLabel}: ${y.toFixed(2)} kg`;
                  return `${dsLabel} (${y.toFixed(2)} kg)`;
                }
              }
            }
          }
        }
      };
    }
    if(window._growthChart){ window._growthChart.destroy(); }
    // Plugin: dibuja un anillo pulsante alrededor del punto actual
    const pulsePlugin = {
      id: 'pulsePoint',
      afterDatasetsDraw(chart){
        try{
          const idx = chart.data.datasets.findIndex(d => d.label === 'Paciente');
          if(idx < 0) return;
          const meta = chart.getDatasetMeta(idx);
          if(!meta || !meta.data || !meta.data.length) return;
          const el = meta.data[0];
          const t = Date.now();
          const r = 14 + 2*Math.sin(t/600);
          const alpha = 0.35 + 0.25*Math.sin(t/600);
          const c = chart.ctx;
          c.save();
          c.beginPath();
          c.arc(el.x, el.y, r, 0, Math.PI*2);
          c.strokeStyle = `rgba(16,185,129,${alpha})`;
          c.lineWidth = 3;
          c.stroke();
          c.restore();
        }catch(_){/* no-op */}
      }
    };
    window._growthChart = new Chart(ctx, { ...config, plugins:[pulsePlugin] });
    window._growthChart.$growthMode = mode;
    // Redibuja para mantener la animación del anillo
    (function animate(){
      if(!window._growthChart) return;
      try{ window._growthChart.update('none'); }catch(_){/* no-op */}
      requestAnimationFrame(animate);
    })();

    // Update (or create) percentile badge
    try {
      const container = document.querySelector('#growth-canvas-wrap');
      if(container){
        let badge = container.querySelector('.percentile-badge');
        const val = (mode==='wfa'? patient._percentileWFA : patient._percentileWFL);
        if(val!=null){
          const rounded = Math.round(val);
          if(!badge){
            badge = document.createElement('div');
            badge.className='percentile-badge';
            badge.style.position='absolute';
            badge.style.top='8px';
            badge.style.right='8px';
            badge.style.background='#1e3a8a';
            badge.style.color='#fff';
            badge.style.padding='4px 8px';
            badge.style.fontSize='.75rem';
            badge.style.borderRadius='4px';
            badge.style.boxShadow='0 1px 3px rgba(0,0,0,0.3)';
            container.style.position='relative';
            container.appendChild(badge);
          }
          badge.textContent = (mode==='wfa'?'Peso/Edad':'Peso/Long')+': P'+rounded;
        } else if(badge){
          badge.remove();
        }
      }
    } catch(_e){ /* silent */ }
  }

  async function open(ctx){
    const overlay = ensureOverlay();
    const gender = ctx.gender || 'Masculino';
  overlay.innerHTML = buildModalHTML(gender);
    overlay.classList.add('show');
    overlay.addEventListener('click', (e)=>{ if(e.target.id===POPUP_ID) close(); });
    const closeBtn = overlay.querySelector('.growth-popup-close');
    if(closeBtn){ closeBtn.addEventListener('click', close); }

    const canvas = overlay.querySelector('#growth-canvas');
    if(!canvas){ return; }
    const chartCtx = canvas.getContext('2d');
    const ready = await ensureChartLoaded();
    if(!ready || !window.Chart){
      const wrap = overlay.querySelector('#growth-canvas-wrap');
      if(wrap){
        wrap.innerHTML = '<div style="padding:16px; text-align:center; color:#b91c1c;">No se pudo cargar Chart.js. Verifica tu conexión o permisos.</div>';
      }
      return;
    }
    // gender already computed above
    // Choose default tab depending on age and available measures
    // Normalize raw weight/height if provided as strings (e.g. '3500 g', '3.5 kg', '62 cm', '0.62 m')
    // IMPORTANT: do not pre-parse height with parseFloat, we need unit detection (m->cm).
    if(ctx.weight != null){
      const wNorm = normalizeWeightKg(ctx.weight);
      if(isFinite(wNorm)) ctx.weight = wNorm;
    }
    if(ctx.height != null){
      const hNorm = normalizeHeightCm(ctx.height);
      if(isFinite(hNorm)) ctx.height = hNorm;
    }
  const ageM = computeAgeInMonths(ctx.ageAtDate);
  const hasW = typeof ctx.weight === 'number' && isFinite(ctx.weight);
  const hasH = typeof ctx.height === 'number' && isFinite(ctx.height);
    let defaultMode = 'wfa';
    if(ageM != null && ageM <= 24 && hasW && hasH){
      defaultMode = 'wfl';
    } else {
      defaultMode = 'wfa';
    }
  renderChart(chartCtx, defaultMode, gender, ctx);

    const tabs = overlay.querySelectorAll('.growth-tabs button');
    tabs.forEach(b=> b.classList.toggle('active', b.dataset.tab===defaultMode));
    tabs.forEach(btn => btn.addEventListener('click', () => {
      tabs.forEach(b=>b.classList.remove('active'));
      btn.classList.add('active');
      renderChart(chartCtx, btn.dataset.tab, gender, ctx);
    }));

    // Helper note if no patient data to plot
    if(!hasW && !hasH){
      const legend = overlay.querySelector('.growth-legend');
      if(legend){
        const note = document.createElement('div');
        note.style.fontSize = '.8rem';
        note.style.color = '#6b7280';
        note.style.textAlign = 'center';
        note.style.marginTop = '6px';
        note.textContent = 'Sugerencia: ingrese el Peso (y la Talla si corresponde) para ver el punto del paciente en la gráfica.';
        legend.after(note);
      }
    }

    // Expanded legend / indicator block
    const legendBlock = document.createElement('div');
    legendBlock.style.marginTop = '12px';
    legendBlock.style.fontSize = '.75rem';
    legendBlock.style.lineHeight = '1.25';
    legendBlock.style.background = '#ffffffcc';
    legendBlock.style.padding = '10px 12px';
    legendBlock.style.border = '1px solid #e2e8f0';
    legendBlock.style.borderRadius = '8px';
    legendBlock.innerHTML = `
      <strong>Indicadores:</strong><br>
      <span style="color:red;font-weight:600;">Líneas rojas continuas:</span> Percentiles extremos (P3 y P97) del estándar OMS.<br>
      <span style="color:red;font-weight:600;">Línea roja punteada:</span> Percentil medio (P50).<br>
      <span style="color:${colorByGender(gender).line};font-weight:600;">Línea verde/morada:</span> Evolución histórica registrada del paciente.<br>
      <span style="color:${colorByGender(gender).point};font-weight:600;">Punto resaltado:</span> Medición actual seleccionada / más reciente.
    `;
    const canvasWrap = overlay.querySelector('#growth-canvas-wrap');
    if(canvasWrap){ canvasWrap.after(legendBlock); }
  }

  function close(){
    const overlay = document.getElementById(POPUP_ID);
    if(overlay){ overlay.remove(); }
    hideGrowthTooltip();
    if(window._growthChart){ try{ window._growthChart.destroy(); }catch{} window._growthChart = null; }
  }

  window.GrowthCharts = { open };
})();
