(function(){
  function nextIndex(container, selector){
    return container.querySelectorAll(selector).length;
  }
  function addIndication(){
    const container = document.getElementById('opt-indications-container');
    const idx = nextIndex(container, '.opt-indication-entry');
    const html = `
      <div class="opt-indication-entry" style="display:flex; flex-direction:column; gap:8px; margin-bottom:8px;">
        <div><select class="form-select" name="indications-${idx}-indication_title">
          <option value="">Seleccione...</option>
          <option value="Tratamiento">Tratamiento</option>
          <option value="Estudio de Laboratorio">Estudio de Laboratorio</option>
          <option value="Estudio de Imagen">Estudio de Imagen</option>
          <option value="Referencia a Especialista">Referencia a Especialista</option>
        </select></div>
        <div><textarea class="form-control" name="indications-${idx}-indication" placeholder="Indicación"></textarea></div>
        <div><button type="button" class="btn btn-outline-danger btn-sm opt-remove-row">Eliminar</button></div>
      </div>`;
    container.insertAdjacentHTML('beforeend', html);
  }
  function removeRow(e){
    const btn = e.target.closest('button.opt-remove-row');
    if(!btn) return;
    // Find the nearest dynamic entry container and remove it
    const selectors = [
      '.opt-indication-entry',
      '.opt-file-entry',
      '.opt-contact-entry',
      '.opt-prosthesis-entry',
      '.opt-representative-entry'
    ];
    let row = null;
    for(const sel of selectors){
      const candidate = btn.closest(sel);
      if(candidate){ row = candidate; break; }
    }
    if(row){ row.remove(); }
  }
  function addFile(){
    const container = document.getElementById('opt-files-container');
    const idx = nextIndex(container, '.opt-file-entry');
    const html = `
      <div class="opt-file-entry" style="display:flex; flex-direction:column; gap:8px; margin-bottom:8px;">
        <div><input type="file" class="form-control opt-upload-file-input" name="files-${idx}-file"></div>
        <div><input class="form-control opt-upload-file-desc" name="files-${idx}-description" placeholder="Descripción"></div>
        <div style="display:flex; gap:8px;"><button type="button" class="btn btn-outline-primary btn-sm opt-upload-btn">Subir</button><button type="button" class="btn btn-outline-danger btn-sm opt-remove-row">Eliminar</button></div>
        <div class="opt-upload-status text-muted small"></div>
      </div>`;
    container.insertAdjacentHTML('beforeend', html);
    // Attach upload handler to the new upload button
    const newEntry = container.querySelector('.opt-file-entry:last-child');
    const uploadBtn = newEntry.querySelector('.opt-upload-btn');
    const fileInput = newEntry.querySelector('.opt-upload-file-input');
    const descInput = newEntry.querySelector('.opt-upload-file-desc');
    const statusEl = newEntry.querySelector('.opt-upload-status');

    // Manual-only upload: enable button only once a file is selected.
    uploadBtn.disabled = true;
    newEntry.dataset.uploaded = '0';
    if(statusEl) statusEl.textContent = 'Selecciona un archivo y luego pulsa "Subir".';

    uploadBtn.addEventListener('click', function(){
      if(!fileInput.files || fileInput.files.length === 0){
        alert('Seleccione un archivo para subir');
        return;
      }
      uploadAttachment(fileInput.files[0], descInput.value || '', newEntry);
    });

    // When the file changes, mark as pending and require an explicit click on "Subir".
    fileInput.addEventListener('change', function(){
      const hasFile = (fileInput.files && fileInput.files.length > 0);
      uploadBtn.disabled = !hasFile;
      newEntry.dataset.uploaded = '0';
      if(statusEl){
        statusEl.textContent = hasFile
          ? ('Archivo seleccionado: ' + (fileInput.files[0] && fileInput.files[0].name ? fileInput.files[0].name : '') + ' (pendiente de subir)')
          : 'Selecciona un archivo y luego pulsa "Subir".';
      }
    });
  }

  function uploadAttachment(file, description, containerEl){
    const statusEl = containerEl.querySelector('.opt-upload-status');
    const uploadBtn = containerEl.querySelector('.opt-upload-btn');
    const form = document.forms['optometry_new_consultation'];
    const csrfEl = form ? form.querySelector('input[name="csrf_token"]') : null;
    const patientIdEl = form ? form.querySelector('[name="patient_id"]') : null;
    const draftIdEl = form ? form.querySelector('[name="draft_id"]') : null;
    const contextEl = form ? form.querySelector('[name="upload_context"]') : null;
    let patient_id = patientIdEl ? patientIdEl.value : '';
    if(!patient_id){
      try{
        patient_id = (new URLSearchParams(window.location.search).get('patient_id') || '').trim();
      } catch(e){
        patient_id = '';
      }
    }
    const fd = new FormData();
    fd.append('attachment', file);
    fd.append('description', description || '');
    fd.append('patient_id', patient_id || '');
    if(draftIdEl && draftIdEl.value) fd.append('draft_id', draftIdEl.value);
    if(contextEl && contextEl.value) fd.append('upload_context', contextEl.value);
    if(csrfEl) fd.append('csrf_token', csrfEl.value);
    statusEl.textContent = 'Subiendo...';
    if(uploadBtn) uploadBtn.disabled = true;
    // Devuelve una Promesa para poder esperar antes de enviar el formulario
    return fetch('/optometry/consulta/upload_attachment', { method: 'POST', body: fd, credentials: 'same-origin' })
      .then(r => r.json())
      .then(data => {
        if(data && data.ok){
          statusEl.textContent = 'Subido: ' + (data.file && data.file.filename ? data.file.filename : 'OK');
          containerEl.dataset.uploaded = '1';
          // Keep disabled until the user changes the file again.
          if(uploadBtn) uploadBtn.disabled = true;
          return true;
        } else {
          statusEl.textContent = 'Error al subir: ' + (data && data.error ? data.error : 'error');
          containerEl.dataset.uploaded = '0';
          if(uploadBtn) uploadBtn.disabled = false;
          return false;
        }
      })
      .catch(() => {
        statusEl.textContent = 'Error de red al subir';
        containerEl.dataset.uploaded = '0';
        if(uploadBtn) uploadBtn.disabled = false;
        return false;
      });
  }
  function addContact(){
    const container = document.getElementById('opt-contact-container');
    const idx = nextIndex(container, '.opt-contact-entry');
    const html = `
      <div class="opt-contact-entry" style="display:flex; flex-direction:column; gap:8px; margin-bottom:8px;">
        <div><input class="form-control" name="contact_lenses-${idx}-lens_type" placeholder="Tipo"></div>
        <div><input class="form-control" name="contact_lenses-${idx}-condition_or_pathology" placeholder="Condición/Patología"></div>
        <div><input class="form-control" name="contact_lenses-${idx}-brand" placeholder="Marca"></div>
        <div><input class="form-control" name="contact_lenses-${idx}-replacement_cycle" placeholder="Reemplazo"></div>
        <div><input class="form-control" name="contact_lenses-${idx}-wearing_schedule" placeholder="Horario"></div>
        <div><input class="form-control" name="contact_lenses-${idx}-notes" placeholder="Notas"></div>
        <div><button type="button" class="btn btn-outline-danger btn-sm opt-remove-row">Eliminar</button></div>
      </div>`;
    container.insertAdjacentHTML('beforeend', html);
  }
  function addProsthesis(){
    const container = document.getElementById('opt-prosthesis-container');
    const idx = nextIndex(container, '.opt-prosthesis-entry');
    const html = `
      <div class="opt-prosthesis-entry" style="display:flex; flex-direction:column; gap:8px; margin-bottom:8px;">
        <div>
          <select class="form-select" name="prosthesis-${idx}-eye_side_code">
            <option value="OD">Ojo derecho</option>
            <option value="OI">Ojo izquierdo</option>
            <option value="AO">Ambos ojos</option>
          </select>
        </div>
        <div>
          <select class="form-select" name="prosthesis-${idx}-condition">
            <option value="">Seleccione...</option>
            <option value="Anoftalmia">Anoftalmia</option>
            <option value="Microftalmia">Microftalmia</option>
            <option value="Enucleación">Enucleación</option>
            <option value="Evisceración">Evisceración</option>
            <option value="Exenteración">Exenteración</option>
            <option value="Trauma ocular">Trauma ocular</option>
            <option value="Tumor ocular">Tumor ocular</option>
            <option value="Tisis Bulbi">Tisis Bulbi</option>
          </select>
        </div>
        <div><button type="button" class="btn btn-outline-danger btn-sm opt-remove-row">Eliminar</button></div>
      </div>`;
    container.insertAdjacentHTML('beforeend', html);
  }
  function addRepresentative(){
    const container = document.getElementById('opt-representatives-container');
    const idx = nextIndex(container, '.opt-representative-entry');
    const html = `
      <div class="row g-2 mb-2 opt-representative-entry">
        <div class="col-md-5"><input class="form-control" name="representatives-${idx}-name" placeholder="Nombre del representante"></div>
        <div class="col-md-3"><input class="form-control" name="representatives-${idx}-relationship" placeholder="Parentesco"></div>
        <div class="col-md-3"><input class="form-control" name="representatives-${idx}-ci" placeholder="CI"></div>
        <div class="col-md-1 d-flex align-items-center"><button type="button" class="btn btn-outline-danger btn-sm opt-remove-row">Eliminar</button></div>
      </div>`;
    container.insertAdjacentHTML('beforeend', html);
  }
  document.addEventListener('DOMContentLoaded', function(){
    const btnInd = document.getElementById('add-opt-indication');
    const btnFile = document.getElementById('add-opt-file');
    const btnContact = document.getElementById('add-opt-contact');
    const btnProst = document.getElementById('add-opt-prosthesis');
    const btnRep = document.getElementById('add-opt-representative');
    if(btnInd) btnInd.addEventListener('click', addIndication);
    if(btnFile) btnFile.addEventListener('click', addFile);
    if(btnContact) btnContact.addEventListener('click', addContact);
    if(btnProst) btnProst.addEventListener('click', addProsthesis);
    if(btnRep) btnRep.addEventListener('click', addRepresentative);
    // Delegate remove buttons
    document.body.addEventListener('click', function(e){
      if(e.target && e.target.matches('.opt-remove-row')){
        removeRow(e);
      }
    });
  });
  // Simple date validator for dd/mm/YYYY used in optometry forms
  function isValidDateDMY(value){
    if(!value) return true; // empty allowed
    var re = /^(\d{2})\/(\d{2})\/(\d{4})$/;
    var m = value.match(re);
    if(!m) return false;
    var day = parseInt(m[1],10), month = parseInt(m[2],10), year = parseInt(m[3],10);
    if(month < 1 || month > 12) return false;
    var dt = new Date(year, month-1, day);
    return dt && (dt.getFullYear() === year) && (dt.getMonth() === month-1) && (dt.getDate() === day);
  }

  // Attach simple validator to the optometry form submit
  var optForm = document.forms['optometry_new_consultation'];
  if(optForm){
    let submitting = false;
    optForm.addEventListener('submit', function(e){
      if(submitting){ return; }
      var consultEl = optForm.querySelector('[name="consultation_date"]') || optForm.querySelector('[name="consultation_date"]');
      var birthEl = optForm.querySelector('[name="patient_birth_date"]');
      var errors = [];
      var consultVal = consultEl && consultEl.value ? consultEl.value.trim() : '';
      var birthVal = birthEl && birthEl.value ? birthEl.value.trim() : '';
      if(consultVal && !isValidDateDMY(consultVal)){
        errors.push('La fecha de consulta debe tener formato dd/mm/YYYY.');
      }
      if(birthVal && !isValidDateDMY(birthVal)){
        errors.push('La fecha de nacimiento debe tener formato dd/mm/YYYY.');
      }
      if(errors.length){
        e.preventDefault();
        alert(errors.join('\n'));
        return false;
      }

      // Manual upload only: block submit if there are selected files not uploaded.
      const entries = Array.from(document.querySelectorAll('.opt-file-entry'));
      const hasPendingSelected = entries.some(entry => {
        const uploaded = entry.dataset.uploaded === '1';
        const fileInput = entry.querySelector('.opt-upload-file-input');
        return (!uploaded && fileInput && fileInput.files && fileInput.files.length > 0);
      });
      if(hasPendingSelected){
        e.preventDefault();
        alert('Hay archivos seleccionados que aún no se han subido. Pulsa "Subir" o elimina la fila.');
        return false;
      }

      submitting = true;
    });
  }
})();