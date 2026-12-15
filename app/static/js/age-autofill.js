/* Age autofill helper (pediatrics)
 * Mirrors backend `_format_age_str(birth_date, ref_date)` in app/app.py.
 * - < 12 months: "N mes(es)"
 * - >= 12 months: "X año(s)" optionally "y Y mes(es)"
 */

(function () {
  function toDateOnly(value) {
    if (!value) return null;
    // Expect ISO yyyy-mm-dd
    const d = new Date(value);
    if (isNaN(d)) return null;
    // Normalize to date-only to avoid TZ issues
    return new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  }

  function dateToISO(dateObj) {
    if (!dateObj || isNaN(dateObj)) return '';
    const yyyy = dateObj.getUTCFullYear();
    const mm = String(dateObj.getUTCMonth() + 1).padStart(2, '0');
    const dd = String(dateObj.getUTCDate()).padStart(2, '0');
    return `${yyyy}-${mm}-${dd}`;
  }

  function monthsBetween(birth, ref) {
    if (!birth || !ref) return null;
    if (ref < birth) return null;

    const bY = birth.getUTCFullYear();
    const bM = birth.getUTCMonth();
    const bD = birth.getUTCDate();

    const rY = ref.getUTCFullYear();
    const rM = ref.getUTCMonth();
    const rD = ref.getUTCDate();

    let months = (rY - bY) * 12 + (rM - bM);
    if (rD < bD) months -= 1;
    if (months < 0) return null;
    return months;
  }

  function formatAgeStr(birthISO, refISO) {
    const b = toDateOnly(birthISO);
    const r = toDateOnly(refISO);
    const months = monthsBetween(b, r);
    if (months === null) return '';

    // Auditoría 4 §3.1: En neonatos (< 1 mes calendario), expresar edad exacta en días de vida (nunca "0 meses")
    if (months === 0) {
      const days = Math.max(0, Math.round((r.getTime() - b.getTime()) / 86400000));
      return days === 1 ? '1 día' : `${days} días`;
    }

    if (months < 12) {
      return months === 1 ? '1 mes' : `${months} meses`;
    }
    const years = Math.floor(months / 12);
    const rem = months % 12;
    const yearPart = years === 1 ? '1 año' : `${years} años`;
    if (rem === 0) return yearPart;
    const monthPart = rem === 1 ? '1 mes' : `${rem} meses`;
    return `${yearPart} y ${monthPart}`;
  }

  function clampInt(val, min, max) {
    if (val === null || val === undefined) return null;
    const s = String(val).trim();
    if (!s) return null;
    const n = parseInt(s, 10);
    if (isNaN(n)) return null;
    return Math.min(max, Math.max(min, n));
  }

  function safeQuery(selOrEl) {
    if (!selOrEl) return null;
    if (typeof selOrEl === 'string') return document.querySelector(selOrEl);
    return selOrEl;
  }

  function init(opts) {
    const birthEl = safeQuery(opts.birthEl || opts.birthSelector);
    const ageEl = safeQuery(opts.ageEl || opts.ageSelector);
    const refEl = safeQuery(opts.refDateEl || opts.refDateSelector);

    const correctedAgeEl = safeQuery(opts.correctedAgeEl || opts.correctedAgeSelector);
    const gestWeeksEl = safeQuery(opts.gestationalWeeksAtBirthEl || opts.gestationalWeeksAtBirthSelector);

    const getBirthISO = function () {
      if (birthEl && birthEl.value) return birthEl.value;
      if (typeof opts.birthValue === 'string') return opts.birthValue;
      return '';
    };
    const getRefISO = function () {
      if (refEl && refEl.value) return refEl.value;
      if (typeof opts.refDateValue === 'string') return opts.refDateValue;
      // Default: today ISO
      const now = new Date();
      const yyyy = now.getFullYear();
      const mm = String(now.getMonth() + 1).padStart(2, '0');
      const dd = String(now.getDate()).padStart(2, '0');
      return `${yyyy}-${mm}-${dd}`;
    };

    if (!ageEl) return;

    const setReadOnly = !!opts.setReadOnly;
    if (setReadOnly) {
      try { ageEl.readOnly = true; ageEl.setAttribute('readonly', 'readonly'); } catch (_) {}
      if (correctedAgeEl) {
        try { correctedAgeEl.readOnly = true; correctedAgeEl.setAttribute('readonly', 'readonly'); } catch (_) {}
      }
    }

    function markManual() {
      // If user types, stop overwriting (only relevant when not readonly)
      ageEl.dataset.autofilled = '0';
    }
    if (!setReadOnly) {
      ageEl.addEventListener('input', markManual);
      if (correctedAgeEl) correctedAgeEl.addEventListener('input', function(){ correctedAgeEl.dataset.autofilled = '0'; });
    }

    function apply() {
      const birthISO = getBirthISO();
      const refISO = getRefISO();
      const formatted = formatAgeStr(birthISO, refISO);
      if (!formatted) return;

      const isEmpty = (ageEl.value || '').trim() === '';
      const wasAutofilled = ageEl.dataset.autofilled === '1';
      if (setReadOnly || isEmpty || wasAutofilled) {
        ageEl.value = formatted;
        ageEl.dataset.autofilled = '1';
      }

      // Corrected age (prematurity)
      if (correctedAgeEl) {
        // Gestational weeks at birth (complete weeks)
        const gestWeeks = clampInt(
          (gestWeeksEl && gestWeeksEl.value) ? gestWeeksEl.value : opts.gestationalWeeksAtBirthValue,
          0,
          45
        );
        // Business rule:
        // - Only compute corrected age when gestational weeks <= 37
        // - If gestational weeks > 37, keep corrected age empty
        if (gestWeeks === null) {
          if (correctedAgeEl.dataset.autofilled === '1') {
            correctedAgeEl.value = '';
            correctedAgeEl.dataset.autofilled = '0';
          }
          return;
        }
        if (gestWeeks > 37) {
          // Enforce blank corrected age for non-premature by definition
          correctedAgeEl.value = '';
          correctedAgeEl.dataset.autofilled = '0';
          return;
        }

        const premWeeks = Math.max(0, 40 - gestWeeks);
        if (premWeeks <= 0) {
          correctedAgeEl.value = '';
          correctedAgeEl.dataset.autofilled = '0';
          return;
        }

        const bDate = toDateOnly(birthISO);
        const rDate = toDateOnly(refISO);
        if (!bDate || !rDate || rDate < bDate) return;

        // correctedStartDate = birth_date + prematurityWeeks*7
        const correctedStart = new Date(bDate.getTime() + premWeeks * 7 * 24 * 60 * 60 * 1000);

        const correctedMonths = monthsBetween(correctedStart, rDate);
        const maxCorrectedMonths = clampInt(opts.maxCorrectedMonths, 1, 60) || 24;
        if (correctedMonths === null || correctedMonths > maxCorrectedMonths) {
          if (correctedAgeEl.dataset.autofilled === '1') {
            correctedAgeEl.value = '';
            correctedAgeEl.dataset.autofilled = '0';
          }
          return;
        }

        const corrStr = formatAgeStr(dateToISO(correctedStart), dateToISO(rDate));
        if (!corrStr) return;
        const corrEmpty = (correctedAgeEl.value || '').trim() === '';
        const corrWasAutofilled = correctedAgeEl.dataset.autofilled === '1';
        if (setReadOnly || corrEmpty || corrWasAutofilled) {
          correctedAgeEl.value = corrStr;
          correctedAgeEl.dataset.autofilled = '1';
        }
      }
    }

    if (birthEl) {
      birthEl.addEventListener('change', apply);
      birthEl.addEventListener('input', apply);
    }
    if (refEl) {
      refEl.addEventListener('change', apply);
      refEl.addEventListener('input', apply);
    }
    if (gestWeeksEl) {
      gestWeeksEl.addEventListener('change', apply);
      gestWeeksEl.addEventListener('input', apply);
    }

    // Initial fill on load
    try {
      apply();
    } catch (_) {
      /* no-op */
    }
  }

  window.AgeAutofill = {
    init,
    formatAgeStr,
  };
})();
