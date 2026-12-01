export async function api(path, key, options = {}) {
  const res = await fetch("/api" + path, { ...options, headers: { "x-api-key": key, ...options.headers } });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : `HTTP ${res.status}`);
  return body;
}
