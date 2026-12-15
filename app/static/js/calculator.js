/**
 * Calculadora de Dosis Pediátrica con Techos Máximos de Seguridad (Dose Ceiling)
 * e Inserción Directa en Prescripción (Auditoría 4 — Sección 2.3).
 */
(function(){
  const BTN_ID = 'open-calculator-btn';
  const POPUP_ID = 'calculator-popup';
  const CLOSE_CLASS = 'calc-close-btn';

  // Vademécum pediátrico seguro sincronizado con app/pediatria/services/dose_calculator.py
  const VADEMECUM = {
    custom: null,
    paracetamol: { name: 'Paracetamol (Acetaminofén)', basis: 'per_dose', recDose: 15, maxMgKg: 15, maxSingleMg: 1000, maxDailyMg: 4000, mg: 160, ml: 5, freq: 6 },
    ibuprofeno:  { name: 'Ibuprofeno', basis: 'per_dose', recDose: 10, maxMgKg: 10, maxSingleMg: 400, maxDailyMg: 1200, mg: 100, ml: 5, freq: 8 },
    amoxicilina: { name: 'Amoxicilina', basis: 'per_day', recDose: 50, maxMgKg: 90, maxSingleMg: 1000, maxDailyMg: 3000, mg: 250, ml: 5, freq: 8 },
    amoxicilina_clavulanico: { name: 'Amoxicilina + Ác. Clavulánico', basis: 'per_day', recDose: 45, maxMgKg: 90, maxSingleMg: 875, maxDailyMg: 2000, mg: 400, ml: 5, freq: 12 },
    azitromicina: { name: 'Azitromicina', basis: 'per_day', recDose: 10, maxMgKg: 12, maxSingleMg: 500, maxDailyMg: 500, mg: 200, ml: 5, freq: 24 },
    cefadroxilo:  { name: 'Cefadroxilo', basis: 'per_day', recDose: 30, maxMgKg: 50, maxSingleMg: 1000, maxDailyMg: 2000, mg: 250, ml: 5, freq: 12 },
    prednisolona: { name: 'Prednisolona', basis: 'per_day', recDose: 1, maxMgKg: 2, maxSingleMg: 60, maxDailyMg: 60, mg: 15, ml: 5, freq: 24 },
    loratadina:   { name: 'Loratadina', basis: 'per_day', recDose: 0.2, maxMgKg: 0.25, maxSingleMg: 10, maxDailyMg: 10, mg: 5, ml: 5, freq: 24 }
  };

  function findPrescriptionField(){
    return document.getElementById('prescription')
      || document.querySelector('textarea[name="prescription"]')
      || document.querySelector('[name$="prescription"]');
  }

  function insertIntoPrescription(lineText){
    const target = findPrescriptionField();
    if(!target){
      alert('No se encontró el campo de Prescripción en el formulario actual.');
      return;
    }
    const prev = (target.value || '').trim();
    target.value = prev ? `${prev}\n• ${lineText}` : `• ${lineText}`;
    target.dispatchEvent(new Event('input', { bubbles: true }));
    target.dispatchEvent(new Event('change', { bubbles: true }));
    target.focus();
  }

  function readFormPatientWeight(){
    const wInput = document.getElementById('weight') || document.querySelector('input[name="weight"]');
    if(!wInput || !wInput.value) return null;
    const raw = String(wInput.value).trim().replace(',', '.');
    const m = raw.match(/[-+]?\d+(?:\.\d+)?/);
    if(!m) return null;
    let num = parseFloat(m[0]);
    if(!isFinite(num) || num <= 0) return null;
    if(!/kg/i.test(raw) && (/\b(g|gr|gramos)\b/i.test(raw) || (num >= 300 && num <= 9999 && raw.indexOf('.') === -1))){
      num = num / 1000.0;
    }
    return (num >= 0.5 && num <= 150) ? Number(num.toFixed(2)) : null;
  }

  function template(){
    return `
    <div class="calc-dialog pcalc">
      <button class="${CLOSE_CLASS}" aria-label="Cerrar calculadora">&times;</button>
      <div id="popup-calc-tabs" class="fields-flex" style="justify-content:center; gap:8px; flex-wrap:wrap; margin:0 0 10px;">
        <button type="button" id="calc-tab-peso" style="padding:6px 10px; border:none; border-bottom:3px solid #1D3557; background:#FFFFFF; color:#1D3557; border-radius:6px; cursor:pointer;">Dosis por peso</button>
        <button type="button" id="calc-tab-ab" style="padding:6px 10px; border:none; border-bottom:3px solid transparent; background:#FFFFFF; color:#1D3557; border-radius:6px; cursor:pointer;">Dosis de antibióticos</button>
        <button type="button" id="calc-tab-drip" style="padding:6px 10px; border:none; border-bottom:3px solid transparent; background:#FFFFFF; color:#1D3557; border-radius:6px; cursor:pointer;">Cálculo por goteo</button>
      </div>
      <div class="calculator-container compact-calc" style="background:#E6F4FB">
        <h2 class="title-line" id="calc-title">
          <svg xmlns="http://www.w3.org/2000/svg" class="icon" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z" />
          </svg>
          Calculadora de Dosis Pediátrica Segura
        </h2>
        <p class="subtitle">Con verificación de techos máximos (Dose Ceiling)</p>

        <!-- Contenido: Dosis por peso -->
        <div id="content-peso">
          <div class="fields-flex">
            <label class="fg" style="flex:1 1 100%;">Fármaco (Vademécum con tope seguro)
              <select id="calc-drug" style="width:100%">
                <option value="custom">— Fórmula libre (sin techo predefinido) —</option>
                <option value="paracetamol">Paracetamol / Acetaminofén (máx. 1000 mg/toma)</option>
                <option value="ibuprofeno">Ibuprofeno (máx. 400 mg/toma)</option>
                <option value="prednisolona">Prednisolona (máx. 60 mg/día)</option>
                <option value="loratadina">Loratadina (máx. 10 mg/día)</option>
              </select>
            </label>
            <label class="fg">Peso (kg)<input style="width:100%" type="number" step="0.01" min="0.5" max="150" id="calc-weight" value="10" required></label>
            <label class="fg">Dosis (mg/kg/toma)<input style="width:100%" type="number" step="0.01" min="0.01" id="calc-dose" value="15" required></label>
            <label class="fg">Conc. mg<input style="width:100%" type="number" step="0.01" min="0.01" id="calc-mg" value="160" required></label>
            <label class="fg">Volumen (ml)<input style="width:100%" type="number" step="0.01" min="0.01" id="calc-ml" value="5" required></label>
            <label class="fg">Freq (h)<input style="width:100%" type="number" step="1" min="1" max="24" id="calc-frequency" value="6" required></label>
            <label class="fg">Duración (días)<input style="width:100%" type="number" step="1" min="1" id="calc-duration" value="3" required></label>
          </div>
          <button type="button" id="calc-run" class="calculate-btn action-btn">Calcular dosis segura</button>
          <div id="calc-result" class="result-card result-area" hidden></div>
          <p class="calc-note foot-note">*peso × dosis × volumen (ml) ÷ concentración (mg), limitado por techo terapéutico</p>
        </div>

        <!-- Contenido: Dosis de antibióticos -->
        <div id="content-ab" hidden>
          <div class="fields-flex">
            <label class="fg" style="flex:1 1 100%;">Antibiótico (Vademécum con tope diario)
              <select id="ab-drug" style="width:100%">
                <option value="custom">— Antibiótico libre —</option>
                <option value="amoxicilina">Amoxicilina (máx. 1000 mg/toma · 3000 mg/día)</option>
                <option value="amoxicilina_clavulanico">Amoxicilina + Ác. Clavulánico (máx. 875 mg/toma)</option>
                <option value="azitromicina">Azitromicina (máx. 500 mg/día)</option>
                <option value="cefadroxilo">Cefadroxilo (máx. 1000 mg/toma · 2000 mg/día)</option>
              </select>
            </label>
            <label class="fg">Peso (kg)<input style="width:100%" type="number" step="0.01" min="0.5" max="150" id="ab-peso" value="20" required></label>
            <label class="fg">Dosis total (mg/kg/día)<input style="width:100%" type="number" step="0.01" min="0.01" id="ab-dosis-dia" value="50" required></label>
            <label class="fg">Presentación (mg)<input style="width:100%" type="number" step="0.01" min="0.01" id="ab-mg" value="250" required></label>
            <label class="fg">Presentación (ml)<input style="width:100%" type="number" step="0.01" min="0.01" id="ab-ml" value="5" required></label>
            <label class="fg">Nº dosis/24h
              <select id="ab-num-dosis" required style="width:100%">
                <option value="1">1 (c/24 h)</option>
                <option value="2">2 (c/12 h)</option>
                <option value="3" selected>3 (c/8 h)</option>
                <option value="4">4 (c/6 h)</option>
              </select>
            </label>
          </div>
          <button type="button" id="ab-run" class="calculate-btn action-btn">Calcular por toma</button>
          <div id="ab-result" class="result-card result-area" hidden></div>
          <p class="calc-note foot-note">*volumen/toma = dosis/toma ÷ (mg/ml), verificado contra techo máximo</p>
        </div>

        <!-- Contenido: Cálculo por goteo -->
        <div id="content-drip" hidden>
          <div class="fields-flex">
            <label class="fg">Volumen total (ml)<input style="width:100%" type="number" step="0.01" min="0.01" id="drip-vol" value="500" required></label>
            <label class="fg">Tiempo (h)<input style="width:100%" type="number" step="0.01" min="0.01" id="drip-time" value="8" required></label>
            <label class="fg">Factor goteo
              <select id="drip-factor" required style="width:100%">
                <option value="20">Macrogotero (20)</option>
                <option value="60">Microgotero (60)</option>
              </select>
            </label>
          </div>
          <button type="button" id="drip-run" class="calculate-btn action-btn">Calcular gotas/min</button>
          <div id="drip-result" class="result-card result-area" hidden></div>
          <p class="calc-note foot-note">*(Volumen × Factor) ÷ (Tiempo × 60)</p>
        </div>
      </div>
    </div>`;
  }

  function ensurePopup(){
    let wrap = document.getElementById(POPUP_ID);
    if(!wrap){
      wrap = document.createElement('div');
      wrap.id = POPUP_ID;
      document.body.appendChild(wrap);
    }
    wrap.innerHTML = template();
    wrap.className = 'calc-overlay';
    wrap.addEventListener('click', e => {
      if(e.target.id === POPUP_ID || e.target.classList.contains(CLOSE_CLASS)) close();
    });
    return wrap;
  }

  function close(){
    const el = document.getElementById(POPUP_ID);
    if(el) el.classList.remove('show');
  }

  function open(){
    const popup = ensurePopup();
    const formW = readFormPatientWeight();
    if(formW){
      const w1 = document.getElementById('calc-weight');
      const w2 = document.getElementById('ab-peso');
      if(w1) w1.value = String(formW);
      if(w2) w2.value = String(formW);
    }
    popup.classList.add('show');
    attachLogic();
  }

  function format(n){
    return n.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function applyCeilingCheck(drugKey, rawSingleMg, dosesPerDay, enteredDoseMgKg){
    const drug = VADEMECUM[drugKey];
    let safeSingleMg = rawSingleMg;
    let safeDailyMg = rawSingleMg * dosesPerDay;
    const warnings = [];
    if(drug){
      if(enteredDoseMgKg > drug.maxMgKg){
        warnings.push(`La pauta ingresada (${enteredDoseMgKg} mg/kg) supera el máximo habitual de ${drug.name} (${drug.maxMgKg} mg/kg).`);
      }
      if(safeSingleMg > drug.maxSingleMg){
        warnings.push(`TECHO POR TOMA APLICADO: ${rawSingleMg.toFixed(1)} mg excede el tope seguro de ${drug.name} (${drug.maxSingleMg} mg/toma).`);
        safeSingleMg = drug.maxSingleMg;
        safeDailyMg = safeSingleMg * dosesPerDay;
      }
      if(safeDailyMg > drug.maxDailyMg){
        warnings.push(`TECHO DIARIO APLICADO: supera el máximo diario de ${drug.name} (${drug.maxDailyMg} mg/día).`);
        safeDailyMg = drug.maxDailyMg;
        safeSingleMg = Math.min(safeSingleMg, safeDailyMg / dosesPerDay);
      }
    }
    return { safeSingleMg, safeDailyMg, warnings, drugName: drug ? drug.name : 'Medicamento' };
  }

  function renderWarningsHtml(warnings){
    if(!warnings.length) return '';
    return `<div style="background:#FEF2F2; border:1px solid #DC2626; color:#991B1B; padding:6px 8px; border-radius:6px; margin-bottom:8px; font-size:.76rem;">
      <strong>Alerta de Seguridad Posológica:</strong>
      <ul style="margin:4px 0 0 16px; padding:0;">${warnings.map(w => `<li>${w}</li>`).join('')}</ul>
    </div>`;
  }

  function attachLogic(){
    const drugSel = document.getElementById('calc-drug');
    if(drugSel){
      drugSel.onchange = () => {
        const d = VADEMECUM[drugSel.value];
        if(!d) return;
        document.getElementById('calc-dose').value = d.basis === 'per_day' ? (d.recDose / (24 / d.freq)).toFixed(2) : d.recDose;
        document.getElementById('calc-mg').value = d.mg;
        document.getElementById('calc-ml').value = d.ml;
        document.getElementById('calc-frequency').value = d.freq;
      };
    }

    const abDrugSel = document.getElementById('ab-drug');
    if(abDrugSel){
      abDrugSel.onchange = () => {
        const d = VADEMECUM[abDrugSel.value];
        if(!d) return;
        document.getElementById('ab-dosis-dia').value = d.recDose;
        document.getElementById('ab-mg').value = d.mg;
        document.getElementById('ab-ml').value = d.ml;
        const nDoses = Math.max(1, Math.min(4, Math.round(24 / d.freq)));
        document.getElementById('ab-num-dosis').value = String(nDoses);
      };
    }

    const runBtn = document.getElementById('calc-run');
    if(!runBtn) return;
    runBtn.onclick = () => {
      const drugKey = (document.getElementById('calc-drug') || {}).value || 'custom';
      const w = parseFloat(document.getElementById('calc-weight').value);
      const d = parseFloat(document.getElementById('calc-dose').value);
      const mg = parseFloat(document.getElementById('calc-mg').value);
      const ml = parseFloat(document.getElementById('calc-ml').value);
      const freq = parseInt(document.getElementById('calc-frequency').value, 10);
      const dur = parseInt(document.getElementById('calc-duration').value, 10);
      if([w, d, mg, ml, freq, dur].some(v => isNaN(v) || v <= 0) || w > 150 || freq > 24){
        alert('Verifique los valores ingresados (Peso: 0.5 a 150 kg; Frecuencia: 1 a 24 h).');
        return;
      }
      const rawSingleMg = w * d;
      const dosesPerDay = 24.0 / freq;
      const check = applyCeilingCheck(drugKey, rawSingleMg, dosesPerDay, d);
      const safeMl = (check.safeSingleMg * ml) / mg;
      const rxText = `${check.drugName} (${mg} mg / ${ml} ml): Administrar ${format(safeMl)} ml (${format(check.safeSingleMg)} mg) vía oral cada ${freq} horas por ${dur} día${dur > 1 ? 's' : ''}.`;

      const resultEl = document.getElementById('calc-result');
      resultEl.innerHTML = `
        ${renderWarningsHtml(check.warnings)}
        <div class="space-y-2" style="font-size:.8rem; line-height:1.35;">
          <p class="flex justify-between"><span class="font-medium">Peso:</span> <span>${w.toFixed(2)} kg</span></p>
          <p class="flex justify-between"><span class="font-medium">Dosis segura/toma:</span> <span>${format(check.safeSingleMg)} mg</span></p>
          <div class="pt-2 mt-2" style="border-top:1px solid #e2e8f0;">
            <p><strong>Suministrar:</strong> <span class="result-highlight">${format(safeMl)} ml</span> cada ${freq} h (${dur} día${dur > 1 ? 's' : ''})</p>
          </div>
          <button type="button" id="calc-insert-rx" style="margin-top:8px; width:100%; padding:6px 10px; background:#1D3557; color:#FFF; border:none; border-radius:6px; cursor:pointer; font-size:.78rem;">
            Insertar en Prescripción
          </button>
        </div>`;
      resultEl.hidden = false;
      const insBtn = document.getElementById('calc-insert-rx');
      if(insBtn) insBtn.onclick = () => insertIntoPrescription(rxText);
      resultEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    };

    const tabPeso = document.getElementById('calc-tab-peso');
    const tabAb   = document.getElementById('calc-tab-ab');
    const tabDrip = document.getElementById('calc-tab-drip');
    const cPeso = document.getElementById('content-peso');
    const cAb   = document.getElementById('content-ab');
    const cDrip = document.getElementById('content-drip');

    function setActive(tab){
      tabPeso.style.borderBottomColor = (tab === 'peso') ? '#1D3557' : 'transparent';
      tabAb.style.borderBottomColor   = (tab === 'ab')   ? '#1D3557' : 'transparent';
      tabDrip.style.borderBottomColor = (tab === 'drip') ? '#1D3557' : 'transparent';
      cPeso.hidden = tab !== 'peso';
      cAb.hidden   = tab !== 'ab';
      cDrip.hidden = tab !== 'drip';
    }
    tabPeso.addEventListener('click', () => setActive('peso'));
    tabAb.addEventListener('click',   () => setActive('ab'));
    tabDrip.addEventListener('click', () => setActive('drip'));
    setActive('peso');

    const abRun = document.getElementById('ab-run');
    if(abRun){
      abRun.onclick = () => {
        const drugKey = (document.getElementById('ab-drug') || {}).value || 'custom';
        const peso = parseFloat(document.getElementById('ab-peso').value);
        const dosisDia = parseFloat(document.getElementById('ab-dosis-dia').value);
        const mg = parseFloat(document.getElementById('ab-mg').value);
        const ml = parseFloat(document.getElementById('ab-ml').value);
        const num = parseInt(document.getElementById('ab-num-dosis').value, 10);
        if([peso, dosisDia, mg, ml, num].some(v => isNaN(v) || v <= 0) || peso > 150){
          alert('Verifique los valores ingresados (Peso: 0.5 a 150 kg).');
          return;
        }
        const rawDiaria = peso * dosisDia;
        const rawPorToma = rawDiaria / num;
        const check = applyCeilingCheck(drugKey, rawPorToma, num, dosisDia);
        const conc = mg / ml;
        const vol = check.safeSingleMg / conc;
        const intervalo = Math.round(24 / num);
        const rxText = `${check.drugName} (${mg} mg / ${ml} ml): Administrar ${format(vol)} ml (${format(check.safeSingleMg)} mg) vía oral cada ${intervalo} horas.`;

        const out = document.getElementById('ab-result');
        out.innerHTML = `
          ${renderWarningsHtml(check.warnings)}
          <div class="space-y-2" style="font-size:.8rem; line-height:1.35;">
            <p class="flex justify-between"><span class="font-medium">Dosis diaria segura:</span> <span>${format(check.safeDailyMg)} mg/día</span></p>
            <p class="flex justify-between"><span class="font-medium">Dosis por toma (c/${intervalo} h):</span> <span>${format(check.safeSingleMg)} mg</span></p>
            <div class="pt-2 mt-2" style="border-top:1px solid #e2e8f0;">
              <p><strong>Volumen por toma:</strong> <span class="result-highlight">${format(vol)} ml</span></p>
            </div>
            <button type="button" id="ab-insert-rx" style="margin-top:8px; width:100%; padding:6px 10px; background:#1D3557; color:#FFF; border:none; border-radius:6px; cursor:pointer; font-size:.78rem;">
              Insertar en Prescripción
            </button>
          </div>`;
        out.hidden = false;
        const insAb = document.getElementById('ab-insert-rx');
        if(insAb) insAb.onclick = () => insertIntoPrescription(rxText);
        out.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      };
    }

    const dripRun = document.getElementById('drip-run');
    if(dripRun){
      dripRun.onclick = () => {
        const vol = parseFloat(document.getElementById('drip-vol').value);
        const time = parseFloat(document.getElementById('drip-time').value);
        const factor = parseInt(document.getElementById('drip-factor').value, 10);
        if([vol, time, factor].some(v => isNaN(v) || v <= 0)){
          alert('Verifique los valores (>0).');
          return;
        }
        const exacto = (vol * factor) / (time * 60);
        const red = Math.round(exacto);
        const out = document.getElementById('drip-result');
        out.innerHTML = `
          <div class="space-y-2" style="font-size:.8rem; line-height:1.35;">
            <p class="flex justify-between"><span class="font-medium">Cálculo exacto:</span> <span>${format(exacto)} gotas/min</span></p>
            <div class="pt-2 mt-2" style="border-top:1px solid #e2e8f0;">
              <p><strong>Velocidad de infusión:</strong> <span class="result-highlight">${red} gotas/min</span></p>
            </div>
          </div>`;
        out.hidden = false;
        out.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      };
    }
  }

  function init(){
    const btn = document.getElementById(BTN_ID);
    if(!btn) return;
    btn.addEventListener('click', open);
  }

  document.addEventListener('DOMContentLoaded', init);
})();
