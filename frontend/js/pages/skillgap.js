import { API } from '../api.js';
import { plot, radar, barH } from '../charts/plotly-helpers.js';
import { showToast, showLoading, hideLoading } from '../ui.js';

export async function init(skills) {
  if (!skills || !skills.length) {
    document.getElementById('skillgap-content').innerHTML =
      `<div class="alert alert-info">📄 Upload your resume on <b>Resume Analysis</b> page first.</div>`;
    return;
  }
  showLoading('Running ML skill gap analysis…');
  try {
    const gap = await API.getSkillGap(skills);
    renderGap(gap, skills);
  } catch(e) { showToast(e.message, 'error'); }
  hideLoading();
}

function renderGap(gap, skills) {
  // Readiness
  const score = gap.readiness_pct || 0;
  document.getElementById('readiness-score').textContent = score + '%';
  const bar = document.getElementById('readiness-bar');
  bar.style.width = score + '%';
  bar.style.background = score>=70 ? 'linear-gradient(90deg,#10b981,#06b6d4)'
                        : score>=40 ? 'linear-gradient(90deg,#f59e0b,#10b981)'
                        : 'linear-gradient(90deg,#ef4444,#f59e0b)';

  // Skill boxes
  document.getElementById('sg-strong').innerHTML  = badges(gap.strong_skills,  'green');
  document.getElementById('sg-weak').innerHTML    = badges(gap.weak_skills,    'amber');
  document.getElementById('sg-missing').innerHTML = badges(gap.missing_skills,  'red');

  // Radar chart
  const rd = gap.radar_data || [];
  if (rd.length) {
    const cats = rd.map(d => d.skill);
    const you  = rd.map(d => d.you);
    const mkt  = rd.map(d => d.market);
    setTimeout(() => plot('radar-chart', radar(cats, you, mkt)), 60);
  }

  // Market demand bar
  if (gap.market_top && gap.market_top.length) {
    const resumeSet = new Set(skills.map(s => s.toLowerCase()));
    const colors = gap.market_top.map(d => resumeSet.has(d.skill) ? '#10b981' : '#6366f1');
    const traces = [{
      x: gap.market_top.map(d => d.demand),
      y: gap.market_top.map(d => d.skill),
      type:'bar', orientation:'h', marker:{color:colors},
      hovertemplate:'<b>%{y}</b><br>Demand: %{x}<extra></extra>'
    }];
    const layout = {
      paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(0,0,0,0)',
      font:{family:'Inter,sans-serif',color:'#94a3b8'},
      height:400, margin:{t:30,b:30,l:130,r:60},
      xaxis:{title:'Market Demand',gridcolor:'rgba(255,255,255,0.06)',zerolinecolor:'rgba(255,255,255,0.06)'},
      yaxis:{automargin:true},
      title:{text:'Market Demand — 🟢 You Have It  🟣 Missing',font:{size:13,color:'#e2e8f0'}},
    };
    setTimeout(() => Plotly.newPlot('market-bar-chart', traces, layout, {responsive:true,displayModeBar:false}), 60);
  }

  // Relevance scores
  const relEl = document.getElementById('relevance-scores');
  if (relEl && gap.relevance_scores) {
    const top = gap.relevance_scores.slice(0,10);
    const max  = top[0]?.score || 1;
    relEl.innerHTML = top.map(r => `
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">
        <span style="min-width:140px;font-size:.83rem;color:#e2e8f0;text-transform:capitalize">${r.skill}</span>
        <div class="progress-wrap" style="flex:1"><div class="progress-bar" style="width:${Math.round(r.score/max*100)}%"></div></div>
        <span style="min-width:45px;text-align:right;font-size:.8rem;color:#6366f1;font-weight:700">${(r.score*100).toFixed(1)}%</span>
      </div>`).join('');
  }

  // Recommendations
  const recEl = document.getElementById('recommendations');
  if (recEl && gap.recommendations) {
    recEl.innerHTML = gap.recommendations.slice(0,8).map(rec => `
      <div class="rec-card">
        <span class="rec-pill ${rec.priority.includes('Hot')?'pill-hot':rec.priority.includes('Growth')?'pill-growth':'pill-core'}">
          ${rec.priority.split(' ').slice(-1)[0]}
        </span>
        <div>
          <div style="font-weight:600;font-size:.9rem;text-transform:capitalize">${rec.skill}</div>
          ${rec.resource ? `<a href="${rec.url}" target="_blank" style="font-size:.78rem;color:#6366f1">${rec.resource} →</a>` : ''}
        </div>
      </div>`).join('');
  }
}

function badges(skills, cls) {
  if (!skills?.length) return '<span style="color:#64748b;font-size:.8rem">None</span>';
  return skills.map(s => `<span class="badge ${cls}">${s}</span>`).join('');
}
