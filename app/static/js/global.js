function previewFullForm() {
  const sections = [];

  // 🧪 Exámenes de Laboratorio
  const labEntries = document.querySelectorAll('.laboratory-entry');
  if (labEntries.length > 0) {
    let labHTML = '<h6>🧪 Exámenes de Laboratorio</h6><ul>';
    labEntries.forEach(entry => {
      const fecha = entry.querySelector('[name$="test_date"]').value;
      const nombre = entry.querySelector('[name$="test_name"]').value;
      const resultado = entry.querySelector('[name$="result"]').value;
      const notas = entry.querySelector('[name$="notes"]').value;
      labHTML += `<li><strong>${nombre}</strong> (${fecha})<br>Resultado: ${resultado || '—'}<br>Notas: ${notas || '—'}</li>`;
    });
    labHTML += '</ul>';
    sections.push(labHTML);
  }

  // 💉 Inmunizaciones
  // Match the class used in templates: 'inmunization-entry' (Spanish) and fallback to 'immunization-entry'
  const immunizations = document.querySelectorAll('.inmunization-entry, .immunization-entry');
  const immList = immunizations;
  if (immList.length > 0) {
    let immHTML = '<h6>💉 Inmunizaciones</h6><ul>';
    immList.forEach(entry => {
      const vacuna = entry.querySelector('[name$="inmunization_name"]').value;
      const fecha = entry.querySelector('[name$="date_of_administration"]').value;
      const lote = entry.querySelector('[name$="notes"]').value;
      immHTML += `<li><strong>${vacuna}</strong> — ${fecha}<br>Lote: ${lote || '—'}</li>`;
    });
    immHTML += '</ul>';
    sections.push(immHTML);
  }

  // 🧠 Habilidades Psicomotoras
  const skills = document.querySelectorAll('.psychomotor-entry');
  if (skills.length > 0) {
    let skillHTML = '<h6>🧠 Habilidades Psicomotoras</h6><ul>';
    skills.forEach(entry => {
      const texto = entry.querySelector('[name$="skill"]').value;
      skillHTML += `<li>${texto}</li>`;
    });
    skillHTML += '</ul>';
    sections.push(skillHTML);
  }

  // 🧬 Serologías
  const serologies = document.querySelectorAll('.serology-entry');
  if (serologies.length > 0) {
    let seroHTML = '<h6>🧬 Serologías</h6><ul>';
    serologies.forEach(entry => {
      const test_name = entry.querySelector('[name$="test_name"]').value;
      const was_done = entry.querySelector('[name$="was_done"]').value || '—';
      const notes = entry.querySelector('[name$="notes"]').value;
      seroHTML += `<li><strong>${test_name}</strong> — ${was_done} (${notes})</li>`;
    });
    seroHTML += '</ul>';
    sections.push(seroHTML);
  }

  // 🧒 Hermanos / Siblings
  const siblings = document.querySelectorAll('.sibling-entry');
  if (siblings.length > 0) {
    let sibHTML = '<h6>🧒 Hermanos</h6><ul>';
    siblings.forEach(entry => {
      const nombre = entry.querySelector('[name$="relation"]').value; // Assuming 'relation' is the name for sibling's name
      const observaciones = entry.querySelector('[name$="notes"]').value;
      sibHTML += `<li><strong>${nombre}</strong> — <br>Observaciones: ${observaciones || '—'}</li>`;
    });
    sibHTML += '</ul>';
    sections.push(sibHTML);
  }

  // 📋 Indicaciones
  const indications = document.querySelectorAll('.indication-entry');
  if (indications.length > 0) {
    let indHTML = '<h6>📋 Indicaciones</h6><ul>';
    indications.forEach(entry => {
      const tipo = entry.querySelector('[name$="indication_title"]').value;
      const descripcion = entry.querySelector('[name$="indication"]').value;
      indHTML += `<li><strong>${tipo}</strong> — ${descripcion}</li>`;
    });
    indHTML += '</ul>';
    sections.push(indHTML);
  }

  // 📋 Render final
  const previewContainer = document.getElementById('clinical-preview');
  previewContainer.innerHTML = sections.length
    ? sections.join('<hr>')
    : '<p>No se ha ingresado ningún dato clínico aún.</p>';
  previewContainer.style.display = 'block';
}
