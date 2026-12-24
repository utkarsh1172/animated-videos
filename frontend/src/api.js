export async function api(path, options = {}) {
  const form = options.body instanceof FormData;
  const headers = { 'X-Monu-Client': 'studio', ...(form ? {} : { 'Content-Type': 'application/json' }), ...options.headers };
  const response = await fetch(`/api${path}`, { ...options, headers });
  let body;
  try { body = await response.json(); } catch { body = {}; }
  if (!response.ok) {
    const detail = typeof body.detail === 'string' ? body.detail : Array.isArray(body.detail)
      ? body.detail.map(item => item.msg).filter(Boolean).join('; ') : '';
    throw new Error(detail || 'The request could not be completed.');
  }
  return body;
}

export const post = (path, body) => api(path, { method: 'POST', body: JSON.stringify(body) });
export const put = (path, body) => api(path, { method: 'PUT', body: JSON.stringify(body) });
