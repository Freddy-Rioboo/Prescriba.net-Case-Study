/**
 * Asistencia clínica en tiempo real para formularios de Optometría (Auditoría 05):
 * 1. Configura pasos ópticos de 0.25 D en Esfera, Cilindro y Adición (+0.50 a +4.00 D).
 * 2. Sincroniza coherencia Cilindro <-> Eje (limpia/deshabilita Eje cuando Cilindro es vacío o 0).
 * 3. Muestra alertas clínicas inmediatas de Tonometría (PIO < 6 mmHg hipotonía; PIO >= 22 mmHg sospecha glaucoma).
 */
(function () {
  'use strict';

  function parseOptNumber(raw) {
    if (raw === null || raw === undefined) return null;
    const s = String(raw).trim().replace(',', '.');
    if (!s) return null;
    const n = Number(s);
    return Number.isFinite(n) ? n : null;
  }

  function setupRxCoherence(root) {
    const scope = root || document;
    scope.querySelectorAll('input[name$="-sphere"]').forEach(function (el) {
      el.setAttribute('step', '0.25');
      el.setAttribute('min', '-30');
      el.setAttribute('max', '30');
    });
    scope.querySelectorAll('input[name$="-cylinder"]').forEach(function (cylInput) {
      cylInput.setAttribute('step', '0.25');
      cylInput.setAttribute('min', '-15');
      cylInput.setAttribute('max', '15');
      const axisName = cylInput.name.replace(/-cylinder$/, '-axis');
      const axisInput = scope.querySelector('input[name="' + CSS.escape(axisName) + '"]');
      if (!axisInput) return;
      axisInput.setAttribute('step', '1');
      axisInput.setAttribute('min', '1');
      axisInput.setAttribute('max', '180');

      function syncAxisState() {
        const cylVal = parseOptNumber(cylInput.value);
        const hasCyl = cylVal !== null && Math.abs(cylVal) > 1e-6;
        if (!hasCyl) {
          axisInput.value = '';
          axisInput.placeholder = '---';
          axisInput.readOnly = true;
          axisInput.style.backgroundColor = '#f1f5f9';
        } else {
          axisInput.readOnly = false;
          axisInput.placeholder = '1-180°';
          axisInput.style.backgroundColor = '';
        }
      }

      cylInput.addEventListener('input', syncAxisState);
      cylInput.addEventListener('change', syncAxisState);
      syncAxisState();
    });
    scope.querySelectorAll('input[name$="-add_power"]').forEach(function (el) {
      el.setAttribute('step', '0.25');
      el.setAttribute('min', '0.50');
      el.setAttribute('max', '4.00');
      el.setAttribute('placeholder', '+0.50 a +4.00');
    });
  }

  function classifyIopValue(val) {
    if (val === null) return null;
    if (val < 0 || val > 90) {
      return { text: 'PIO fuera de rango fisiológico (0–90 mmHg)', cls: 'text-danger fw-bold' };
    }
    if (val < 6) {
      return { text: '⚠ Alerta clínica: Hipotonía ocular (< 6 mmHg)', cls: 'text-warning fw-bold' };
    }
    if (val >= 22) {
      return { text: '⚠ Alerta clínica: Hipertensión ocular / sospecha de glaucoma (≥ 22 mmHg)', cls: 'text-danger fw-bold' };
    }
    if (val < 10) {
      return { text: 'Límite inferior sin hipotonía crítica (6–9 mmHg)', cls: 'text-muted' };
    }
    return { text: 'Rango fisiológico normal (10–21 mmHg)', cls: 'text-success' };
  }

  function setupIopAlerts(root) {
    const scope = root || document;
    ['right_eye_intraocular_pressure', 'left_eye_intraocular_pressure'].forEach(function (fieldName) {
      const input = scope.querySelector('input[name="' + fieldName + '"]');
      if (!input) return;
      let badge = scope.querySelector('[data-iop-alert-for="' + fieldName + '"]');
      if (!badge) {
        badge = document.createElement('div');
        badge.setAttribute('data-iop-alert-for', fieldName);
        badge.style.fontSize = '0.85rem';
        badge.style.marginTop = '4px';
        input.insertAdjacentElement('afterend', badge);
      }

      function renderAlert() {
        const val = parseOptNumber(input.value);
        const info = classifyIopValue(val);
        if (!info) {
          badge.textContent = '';
          badge.className = '';
          input.style.borderColor = '';
          return;
        }
        badge.textContent = info.text;
        badge.className = info.cls;
        if (val >= 22) input.style.borderColor = '#dc2626';
        else if (val < 6) input.style.borderColor = '#d97706';
        else input.style.borderColor = '';
      }

      input.addEventListener('input', renderAlert);
      input.addEventListener('change', renderAlert);
      renderAlert();
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    setupRxCoherence(document);
    setupIopAlerts(document);
  });
})();
