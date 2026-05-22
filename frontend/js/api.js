/* API wrapper */
const BASE = window.location.origin;

async function api(path, opts = {}) {
  const res = await fetch(BASE + path, opts);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export const API = {
  parseResume:   (file)            => { const fd=new FormData(); fd.append('file',file); return api('/api/resume/parse',{method:'POST',body:fd}); },
  getJobs:       (skill)           => api(`/api/jobs/${encodeURIComponent(skill)}`),
  matchJobs:     (skills, jobs)    => api('/api/jobs/match',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({skills,jobs})}),
  getSkillGap:   (skills)          => api('/api/skill-gap',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({skills})}),
  getStats:      ()                => api('/api/dataset/stats'),
  getForecast:   (skills, months)  => api('/api/ml/forecast',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({skills,months})}),
  getGrowth:     ()                => api('/api/forecast/growth'),
  getSkillsList: ()                => api('/api/forecast/skills'),
  predictSalary: (payload)         => api('/api/ml/salary-predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}),
  predictOffer:  (payload)         => api('/api/ml/offer-predict', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}),
  getModelInfo:  ()                => api('/api/ml/model-info'),
  getPulseCounts:(skills)          => api(`/api/pulse/counts?skills=${encodeURIComponent(skills.join(','))}`),
  getTrending:   (query)           => api(`/api/pulse/trending?query=${encodeURIComponent(query)}`),
};
