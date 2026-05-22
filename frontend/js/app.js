import { init as initResume   } from './pages/resume.js';
import { init as initSkillGap } from './pages/skillgap.js';
import { init as initForecast } from './pages/forecast.js';
import { init as initPredict  } from './pages/predict.js';

export { showToast, showLoading, hideLoading } from './ui.js';

const PAGES = ['home','resume','skillgap','forecast','predict'];
const _init = {};

export function navigate(page) {
  if (!PAGES.includes(page)) page = 'home';
  PAGES.forEach(p => document.getElementById('page-'+p)?.classList.remove('active'));
  document.getElementById('page-'+page)?.classList.add('active');
  document.querySelectorAll('.nav-link').forEach(l => l.classList.toggle('active', l.dataset.page===page));
  window.location.hash = page;
  if (!_init[page]) {
    _init[page] = true;
    const skills = JSON.parse(sessionStorage.getItem('skills')||'[]');
    if (page==='resume')   initResume();
    if (page==='skillgap') initSkillGap(skills);
    if (page==='forecast') initForecast();
    if (page==='predict')  initPredict(skills);
  }
}

document.querySelectorAll('.nav-link').forEach(l => l.addEventListener('click', ()=>navigate(l.dataset.page)));
document.querySelectorAll('[data-goto]').forEach(el => el.addEventListener('click', ()=>navigate(el.dataset.goto)));

const hash = window.location.hash.replace('#','') || 'home';
navigate(hash);

// Status pill
fetch('/api/ml/model-info')
  .then(() => {
    const p = document.getElementById('status-pill');
    p.className = 'status-pill loaded';
    p.innerHTML = '🟢 ML API Ready';
  }).catch(() => {
    document.getElementById('status-pill').innerHTML = '🔴 API Offline';
  });
