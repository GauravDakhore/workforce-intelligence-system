import { API } from '../api.js';
import { showToast, showLoading, hideLoading } from '../ui.js';

let _skills = [];

export function init() {
  const zone  = document.getElementById('upload-zone');
  const input = document.getElementById('resume-input');

  // Drag & drop
  zone.addEventListener('dragover',  e => { e.preventDefault(); zone.classList.add('drag-over'); });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', e => {
    e.preventDefault(); zone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  });
  input.addEventListener('change', () => { if (input.files[0]) handleFile(input.files[0]); });

  document.getElementById('job-search-btn').addEventListener('click', searchJobs);
  document.getElementById('reupload-btn').addEventListener('click', () => {
    document.getElementById('upload-section').style.display = 'block';
    document.getElementById('results-section').style.display = 'none';
  });
}

async function handleFile(file) {
  if (!file.name.toLowerCase().endsWith('.pdf'))
    return showToast('Please upload a PDF file', 'warn');
  showLoading('Parsing resume with NLP…');
  try {
    const res = await API.parseResume(file);
    _skills = res.skills;
    sessionStorage.setItem('skills', JSON.stringify(_skills));
    sessionStorage.setItem('categories', JSON.stringify(res.categories));
    renderResults(res);
    showToast(`✅ Found ${res.skill_count} skills`, 'success');
  } catch(e) { showToast('Parse failed: ' + e.message, 'error'); }
  hideLoading();
}

function renderResults(res) {
  document.getElementById('upload-section').style.display = 'none';
  document.getElementById('results-section').style.display = 'block';
  document.getElementById('r-skill-count').textContent = res.skill_count;
  document.getElementById('r-word-count').textContent  = res.word_count.toLocaleString();

  const catEl = document.getElementById('skill-categories');
  catEl.innerHTML = '';
  for (const [cat, skills] of Object.entries(res.categories || {})) {
    if (!skills.length) continue;
    catEl.insertAdjacentHTML('beforeend', `
      <div class="skill-group">
        <div class="skill-cat">${cat}</div>
        <div class="badges">${skills.map(s => `<span class="badge">${s}</span>`).join('')}</div>
      </div>`);
  }

  const sel = document.getElementById('skill-select');
  sel.innerHTML = _skills.map(s => `<option value="${s}">${s}</option>`).join('');
}

async function searchJobs() {
  const skill = document.getElementById('skill-select').value;
  if (!skill) return showToast('Select a skill first', 'warn');
  showLoading(`Searching live jobs for "${skill}"…`);
  try {
    const res = await API.getJobs(skill);
    if (!res.jobs.length) {
      document.getElementById('job-results').innerHTML =
        '<div class="alert alert-warn">No live jobs found for this skill.</div>';
      return;
    }

    // ML: score jobs against resume skills
    let jobs = res.jobs;
    if (_skills.length) {
      try {
        const matched = await API.matchJobs(_skills, jobs);
        jobs = matched.ranked_jobs;
      } catch(_) {}
    }

    document.getElementById('job-results').innerHTML = `
      <div class="alert alert-success" style="margin-bottom:1rem">
        Found <b>${res.count}</b> live jobs${_skills.length ? ' — sorted by ML match score' : ''}
      </div>
      ${jobs.map(job => `
        <div class="job-card">
          ${ job.match_pct !== undefined
            ? `<div style="position:absolute;top:14px;right:16px;background:${job.match_pct>60?'rgba(16,185,129,.18)':'rgba(99,102,241,.18)'};
                  border:1px solid ${job.match_pct>60?'rgba(16,185,129,.4)':'rgba(99,102,241,.3)'};
                  border-radius:20px;padding:2px 10px;font-size:.75rem;font-weight:700;
                  color:${job.match_pct>60?'#6ee7b7':'#a5b4fc'}">
                🎯 ${job.match_pct}% match
               </div>`
            : ''}
          <div class="job-title">${job.Title || 'N/A'}</div>
          <div class="job-company">🏢 ${job.Company || 'N/A'}</div>
          <div class="job-meta">
            ${job.Location ? '📍 '+job.Location : ''}
            ${job.Type && job.Type!=='N/A' ? ' &nbsp;|&nbsp; ⏱ '+job.Type : ''}
            ${job.Salary && job.Salary!=='N/A' ? ' &nbsp;|&nbsp; 💰 '+job.Salary : ''}
          </div>
          ${job.Description ? `<div class="job-desc">${job.Description.slice(0,180)}…</div>` : ''}
          ${job.Link && job.Link!=='#'
            ? `<a href="${job.Link}" target="_blank" class="job-apply">Apply Now →</a>` : ''}
        </div>`).join('')}`;
    showToast(`${res.count} jobs loaded`, 'success');
  } catch(e) { showToast(e.message, 'error'); }
  hideLoading();
}
