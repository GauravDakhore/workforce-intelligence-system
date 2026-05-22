import { API } from '../api.js';
import { showToast, showLoading, hideLoading } from '../ui.js';

let _skills = [];

export async function init(skills) {
  _skills = skills || JSON.parse(sessionStorage.getItem('skills')||'[]');
  prefillSkills(_skills);
  document.getElementById('salary-predict-btn').addEventListener('click', runSalary);
  document.getElementById('offer-predict-btn').addEventListener('click', runOffer);
  loadModelInfo();
}

function prefillSkills(skills) {
  const inp = document.getElementById('pred-skills');
  if(inp) inp.value = skills.join(', ');
}

async function loadModelInfo() {
  try {
    const info = await API.getModelInfo();
    const el   = document.getElementById('model-info-box');
    if(!el) return;
    el.innerHTML = `
      <div class="grid-3" style="gap:.8rem">
        ${Object.entries(info).map(([name,m])=>`
          <div class="card" style="padding:.9rem 1.1rem">
            <div style="font-size:.72rem;color:#64748b;text-transform:uppercase;letter-spacing:.07em;margin-bottom:4px">${name.replace('_',' ')}</div>
            <div style="font-size:.82rem;color:#a5b4fc;font-weight:600">${m.algorithm}</div>
            ${m.r2!==undefined       ? `<div style="font-size:.78rem;color:#94a3b8;margin-top:2px">R² ${m.r2} | MAE ${m.mae_lpa} LPA</div>`:``}
            ${m.accuracy!==undefined ? `<div style="font-size:.78rem;color:#94a3b8;margin-top:2px">Accuracy ${(m.accuracy*100).toFixed(1)}%</div>`:''}
            ${m.skills_trained!==undefined?`<div style="font-size:.78rem;color:#94a3b8;margin-top:2px">${m.skills_trained} skills trained</div>`:''}
            ${m.vocab_size!==undefined    ?`<div style="font-size:.78rem;color:#94a3b8;margin-top:2px">Vocab ${m.vocab_size}</div>`:''}
          </div>`).join('')}
      </div>`;
  } catch(_) {}
}

function buildPayload() {
  const skillsRaw = document.getElementById('pred-skills')?.value || '';
  const skills = skillsRaw.split(',').map(s=>s.trim()).filter(Boolean);
  return {
    skills,
    degree:                document.getElementById('pred-degree')?.value    || 'B.Tech',
    work_type:             document.getElementById('pred-worktype')?.value  || 'Full-Time',
    company_type:          document.getElementById('pred-company')?.value   || 'Product-Based',
    remote:                document.getElementById('pred-remote')?.checked  || false,
    aptitude_test:         document.getElementById('pred-aptitude')?.checked || true,
    coding_test:           document.getElementById('pred-coding')?.checked  || true,
    internship_experience: document.getElementById('pred-internship')?.checked || true,
    interview_count:  parseInt(document.getElementById('pred-interviews')?.value)||2,
    selection_rounds: parseInt(document.getElementById('pred-rounds')?.value)   ||3,
    experience_required: 0,
  };
}

async function runSalary() {
  const payload = buildPayload();
  if(!payload.skills.length) return showToast('Enter at least one skill','warn');
  showLoading('Predicting salary with GradientBoosting model…');
  try {
    const res = await API.predictSalary(payload);
    document.getElementById('salary-result').innerHTML = `
      <div style="display:flex;align-items:center;gap:2rem;flex-wrap:wrap;margin-top:1.2rem">
        <div style="text-align:center">
          <div style="font-size:.75rem;color:#64748b;text-transform:uppercase;letter-spacing:.08em">Predicted Salary</div>
          <div style="font-size:3rem;font-weight:900;color:#6ee7b7">₹${res.predicted_lpa} LPA</div>
          <div style="font-size:.85rem;color:#94a3b8">Range: ₹${res.range[0]} – ₹${res.range[1]} LPA</div>
          <div style="font-size:.75rem;color:#64748b;margin-top:4px">Model MAE: ±${res.model_mae} LPA | R²: ${res.model_r2}</div>
        </div>
        <div style="flex:1;min-width:200px">
          <div style="font-size:.8rem;color:#94a3b8;margin-bottom:8px;font-weight:600">Top Influencing Factors</div>
          ${(res.top_factors||[]).map(f=>`
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
              <span style="min-width:130px;font-size:.8rem;color:#e2e8f0;text-transform:capitalize">${f.feature}</span>
              <div class="progress-wrap" style="flex:1"><div class="progress-bar" style="width:${Math.round(f.importance*300)}%;max-width:100%"></div></div>
              <span style="font-size:.75rem;color:#a5b4fc;min-width:38px;text-align:right">${(f.importance*100).toFixed(1)}%</span>
            </div>`).join('')}
        </div>
      </div>`;
    showToast('Salary predicted ✓','success');
  } catch(e) { showToast(e.message,'error'); }
  hideLoading();
}

async function runOffer() {
  const payload = buildPayload();
  if(!payload.skills.length) return showToast('Enter at least one skill','warn');
  showLoading('Predicting offer probability with RandomForest…');
  try {
    const res = await API.predictOffer(payload);
    const pct  = res.offer_pct;
    const color = pct>=70?'#6ee7b7':pct>=50?'#fcd34d':'#fca5a5';
    document.getElementById('offer-result').innerHTML = `
      <div style="margin-top:1.2rem">
        <div style="display:flex;align-items:center;gap:2rem;flex-wrap:wrap">
          <div style="text-align:center;min-width:160px">
            <div style="font-size:.75rem;color:#64748b;text-transform:uppercase;letter-spacing:.08em">Offer Probability</div>
            <div style="font-size:3rem;font-weight:900;color:${color}">${pct}%</div>
            <div style="font-size:1rem;font-weight:600;color:#e2e8f0;margin-top:4px">${res.verdict}</div>
            <div style="font-size:.72rem;color:#64748b;margin-top:2px">Model Acc: ${(res.model_accuracy*100).toFixed(1)}%</div>
          </div>
          <div style="flex:1;min-width:200px">
            <div class="progress-wrap" style="height:14px;margin-bottom:1rem">
              <div class="progress-bar" style="width:${pct}%;background:linear-gradient(90deg,${color},${color}99)"></div>
            </div>
            ${res.tips?.length?`
              <div style="font-size:.82rem;color:#94a3b8;font-weight:600;margin-bottom:8px">💡 Tips to Improve</div>
              <ul style="list-style:none;padding:0">
                ${res.tips.map(t=>`<li style="font-size:.83rem;color:#94a3b8;padding:5px 0;border-bottom:1px solid rgba(255,255,255,0.06)">→ ${t}</li>`).join('')}
              </ul>`:'<div class="alert alert-success">Your profile looks strong! 🎉</div>'}
          </div>
        </div>
      </div>`;
    showToast('Offer prediction complete ✓','success');
  } catch(e) { showToast(e.message,'error'); }
  hideLoading();
}
