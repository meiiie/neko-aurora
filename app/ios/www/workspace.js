import { workspaceURL } from './host.js';

const form = document.querySelector('#workspace');
const input = document.querySelector('#host');
const message = document.querySelector('#message');
const button = form.querySelector('button');
const key = 'aurora.workspace';
const browser = window.Capacitor?.Plugins?.Browser;
let opening = false;

async function openWorkspace() {
  if (opening) return;
  let url;
  try {
    url = workspaceURL(input.value);
  } catch {
    message.textContent = 'Hãy nhập địa chỉ HTTPS của Aurora. Bạn có thể thêm /app/ ở cuối.';
    input.setAttribute('aria-invalid', 'true');
    input.focus();
    return;
  }
  opening = true;
  button.disabled = true;
  message.textContent = '';
  input.removeAttribute('aria-invalid');
  try {
    if (browser) await browser.open({ url });
    else window.location.assign(url);
    try { localStorage.setItem(key, url); } catch { /* Storage can be unavailable. */ }
  } catch {
    message.textContent = 'Chưa mở được máy chủ. Kiểm tra địa chỉ và thử lại.';
  } finally {
    opening = false;
    button.disabled = false;
  }
}

form.addEventListener('submit', event => { event.preventDefault(); void openWorkspace(); });
input.addEventListener('input', () => { input.removeAttribute('aria-invalid'); message.textContent = ''; });
try {
  const saved = localStorage.getItem(key);
  if (saved) {
    input.value = workspaceURL(saved);
    if (browser) void openWorkspace();
  }
} catch { /* An invalid or unavailable saved address leaves the form available. */ }
