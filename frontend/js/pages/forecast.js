import { API } from '../api.js';
import { plot, buildForecastChart, barH, donut, heatmap } from '../charts/plotly-helpers.js';
import { showToast, showLoading, hideLoading } from '../ui.js';

let _skills = [], _stats = null, _forecastData = [], _growthData = [];

export async function init() {
  try {
    _skills = (await API.getSkillsList()).skills;
    buildSkillCheckboxes();
    _stats  = await API.getStats();
    renderMetrics();
    renderSalaryTab();
    renderRolesTab();
    await renderGrowthTab();
  } catch(e) { showToast('Failed to load data: '+e.message,'error'); }

  document.getElementById('run-forecast-btn').addEventListener('click', runForecast);
  document.getElementById('pulse-search-btn').addEventListener('click', runPulseSearch);
  setupTabs();

  // Auto-run forecast with default skills
  const resumeSkills = JSON.parse(sessionStorage.getItem('skills')||'[]');
  const defaults = resumeSkills.filter(s=>_skills.includes(s)).slice(0,5) || _skills.slice(0,5);
  defaults.forEach(s => {
    const cb = document.querySelector(`.skill-cb[value="${s}"]`);
    if(cb) cb.checked = true;
  });
  await runForecast();
}

function buildSkillCheckboxes() {
  const c = document.getElementById('skill-checkboxes');
  c.innerHTML = '';
  _skills.slice(0,24).forEach(s => {
    c.insertAdjacentHTML('beforeend',`
      <label class="skill-checkbox-label" title="${s}">
        <input type="checkbox" value="${s}" class="skill-cb">
        <span class="badge">${s}</span>
      </label>`);
  });
}

function renderMetrics() {
  if(!_stats) return;
  document.getElementById('f-total').textContent  = (_stats.total_records||0).toLocaleString();
  document.getElementById('f-salary').textContent = '₹'+(_stats.avg_salary||0).toFixed(2);
  document.getElementById('f-city').textContent   = _stats.top_city||'N/A';
  document.getElementById('f-role').textContent   = (_stats.top_role||'N/A').split(' ')[0];
}

function renderSalaryTab() {
  if(!_stats?.salary_by_skill?.length) return;
  const top = _stats.salary_by_skill.slice(0,15);
  const c = barH(top.map(d=>d.Skill), top.map(d=>d['Avg LPA']), 'Avg Salary by Skill (LPA)');
  plot('salary-chart', c);
}

function renderRolesTab() {
  if(_stats?.role_demand?.length) {
    const c = barH(_stats.role_demand.map(d=>d.Role), _stats.role_demand.map(d=>d.Openings), 'Top Roles');
    plot('role-chart', c);
  }
  if(_stats?.city_demand?.length) {
    const c = donut(_stats.city_demand.map(d=>d.City), _stats.city_demand.map(d=>d.Openings), 'Hiring by City');
    plot('city-chart', c);
  }
}

async function renderGrowthTab() {
  try {
    const res = await API.getGrowth();
    _growthData = res.data || [];
    const tbody = document.getElementById('growth-tbody');
    if(!_growthData.length){
      tbody.innerHTML='<tr><td colspan="6" style="text-align:center;color:#64748b">No data</td></tr>';
      return;
    }
    tbody.innerHTML = _growthData.map(r => {
      const gv = Number(r['Growth %']);
      const cv = Number(r['CAGR %']);
      const gc = gv>20?'td-green':gv<0?'td-red':'td-amber';
      const cc = cv>15?'td-green':cv<0?'td-red':'';
      return `<tr>
        <td>${r['#']}</td>
        <td style="font-weight:600;text-transform:capitalize">${r['Skill']}</td>
        <td>${r['Trend']}</td>
        <td class="${gc}">${gv.toFixed(1)}%</td>
        <td class="${cc}">${cv.toFixed(1)}%</td>
        <td>${r['Latest Demand']}</td>
      </tr>`;
    }).join('');

    const top = _growthData.slice(0,15).reverse();
    const c = barH(top.map(d=>d.Skill), top.map(d=>Number(d['Growth %'])), 'Growth % by Skill',
      [[0,'#ef4444'],[0.5,'#f59e0b'],[1,'#10b981']]);
    plot('growth-chart', c);
  } catch(e) {}
}

async function runForecast() {
  const selected = [...document.querySelectorAll('.skill-cb:checked')].map(c=>c.value);
  if(!selected.length) return showToast('Select at least one skill','warn');
  const months = parseInt(document.getElementById('forecast-months').value)||12;

  showLoading('Running Ridge Regression forecast…');
  try {
    const res = await API.getForecast(selected, months);
    _forecastData = res.data || [];
    if(!_forecastData.length){ showToast('No forecast data returned','warn'); return; }

    const { traces, layout } = buildForecastChart(_forecastData, selected);
    plot('forecast-chart', { traces, layout });
    renderForecastCards(selected);
    buildHeatmap(selected);
    showToast('Forecast ready ✓','success');
  } catch(e) { showToast(e.message,'error'); }
  hideLoading();
}

function renderForecastCards(skills) {
  const grid = document.getElementById('forecast-cards');
  grid.innerHTML = '';
  skills.forEach(skill => {
    const fore = _forecastData.filter(d=>d.skill===skill&&d.type==='Forecast');
    const hist = _forecastData.filter(d=>d.skill===skill&&d.type==='Historical');
    if(!fore.length) return;
    const next  = fore[0].demand;
    const last  = hist.length ? hist[hist.length-1].demand : next;
    const delta = next - last;
    const arrow = delta>=0 ? '🟢 +' : '🔴 ';
    grid.insertAdjacentHTML('beforeend',`
      <div class="card" style="text-align:center">
        <div style="font-size:.72rem;color:#64748b;text-transform:uppercase;letter-spacing:.08em;margin-bottom:6px">${skill}</div>
        <div style="font-size:1.9rem;font-weight:800;color:#a5b4fc">${Math.round(next)}</div>
        <div style="font-size:.82rem;color:#94a3b8;margin-top:4px">${arrow}${Math.abs(delta).toFixed(0)} vs last month</div>
      </div>`);
  });
}

function buildHeatmap(skills) {
  const months = [...new Set(_forecastData.filter(d=>d.type==='Historical').map(d=>d.month))].sort();
  if(!months.length) return;
  const z = skills.map(skill =>
    months.map(m => {
      const row = _forecastData.find(d=>d.skill===skill&&d.month===m&&d.type==='Historical');
      return row ? row.demand : 0;
    })
  );
  const xLabels = months.map(m=>{const d=new Date(m);return d.toLocaleDateString('en',{month:'short',year:'2-digit'});});
  const c = heatmap(z, xLabels, skills, 'Skill Demand Heatmap (Historical)');
  plot('heatmap-chart', c);
}

async function runPulseSearch() {
  const query = document.getElementById('pulse-query').value.trim()||'software engineer jobs India';
  showLoading('Fetching live jobs…');
  try {
    const res = await API.getTrending(query);
    const container = document.getElementById('pulse-jobs');
    if(!res.jobs?.length){
      container.innerHTML='<div class="alert alert-warn">No results. Try a different query.</div>';
      return;
    }
    container.innerHTML = res.jobs.map(job=>`
      <div class="job-card">
        <div class="job-title">${job.Title||'N/A'}</div>
        <div class="job-company">🏢 ${job.Company||'N/A'}</div>
        <div class="job-meta">
          ${job.Location?'📍 '+job.Location:''}
          ${job.Type&&job.Type!=='N/A'?' | ⏱ '+job.Type:''}
          ${job.Posted&&job.Posted!=='N/A'?' | 📅 '+job.Posted:''}
        </div>
        ${job.Link&&job.Link!=='#'?`<a href="${job.Link}" target="_blank" class="job-apply">Apply Now →</a>`:''}
      </div>`).join('');
    showToast(`Found ${res.count} live postings`,'success');
  } catch(e) { showToast(e.message,'error'); }
  hideLoading();
}

async function loadPulseCounts() {
  showLoading('Fetching live counts…');
  try {
    const res = await API.getPulseCounts(_skills.slice(0,10));
    const data = (res.data||[]).filter(d=>d.Live_Count>0).sort((a,b)=>b.Live_Count-a.Live_Count);
    if(data.length) {
      const c = barH(data.map(d=>d.Skill), data.map(d=>d.Live_Count), '🌐 Live Job Counts (JSearch API)');
      plot('pulse-counts-chart', c);
    } else {
      document.getElementById('pulse-counts-chart').innerHTML =
        '<div class="alert alert-warn">No live data — API may be rate-limited.</div>';
    }
  } catch(e) {}
  hideLoading();
}

function setupTabs() {
  document.querySelectorAll('#forecast-tabs .tab-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      document.querySelectorAll('#forecast-tabs .tab-btn').forEach(b=>b.classList.remove('active'));
      document.querySelectorAll('.tab-panel').forEach(p=>p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById(btn.dataset.tab).classList.add('active');
      if(btn.dataset.tab==='tab-pulse' && !btn.dataset.loaded) {
        btn.dataset.loaded='1';
        await loadPulseCounts();
      }
    });
  });
}
