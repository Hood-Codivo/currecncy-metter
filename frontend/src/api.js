// VITE_* values are public. Only the backend URL belongs in build configuration.
const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
let token = '';
try { token = sessionStorage.getItem('currency-meter-access') || ''; } catch {}
export function setAccessToken(value) {
  token = value;
  try { value ? sessionStorage.setItem('currency-meter-access', value) : sessionStorage.removeItem('currency-meter-access'); } catch {}
}
export function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  return fetch(`${base}${path}`, { ...options, headers }).then(response => {
    if (response.status === 401) window.dispatchEvent(new Event('currency-meter-unauthorized'));
    return response;
  });
}
