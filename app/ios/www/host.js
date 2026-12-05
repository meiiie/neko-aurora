// An Aurora workspace always starts at /app/. Never persist credentials or a deep link.
export function workspaceURL(value) {
  const input = value.trim();
  if (!/^https:\/\//i.test(input) || /[\s\\?#@]/u.test(input)) throw new Error('invalid_workspace');
  const url = new URL(input);
  const host = url.hostname.toLowerCase().replace(/\.$/, '');
  const dns = host.length <= 253 && host.split('.').every(label =>
    /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label));
  if (!dns && !/^\[[0-9a-f:]+\]$/.test(host)) throw new Error('invalid_workspace');
  if (url.protocol !== 'https:' || url.username || url.password ||
      !['/', '/app', '/app/'].includes(url.pathname) ||
      host === 'localhost' || host.endsWith('.localhost') || host.endsWith('.invalid') ||
      host === '0.0.0.0' || host === '[::]' || host === '[::1]' || host.startsWith('127.')) {
    throw new Error('invalid_workspace');
  }
  url.hostname = host;
  return new URL('/app/', url.origin).href;
}
