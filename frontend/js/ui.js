/* UI Feedback Utilities */

export function showToast(msg, type = 'info') {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.className = 'show ' + type;
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.className = '', 3000);
}

export function showLoading(msg = 'Loading…') {
  const msgEl = document.getElementById('loading-msg');
  const loadEl = document.getElementById('loading');
  if (msgEl) msgEl.textContent = msg;
  if (loadEl) loadEl.classList.add('show');
}

export function hideLoading() {
  const loadEl = document.getElementById('loading');
  if (loadEl) loadEl.classList.remove('show');
}
