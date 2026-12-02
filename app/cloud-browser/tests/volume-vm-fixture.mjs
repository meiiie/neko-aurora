// Installed only in the acceptance guest, on a newly created fixture volume.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { access, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { createWorker } from '../server.mjs';

async function exists(path) {
  try { await access(path); return true; }
  catch (error) { if (error.code === 'ENOENT') return false; throw error; }
}

const state = '/data/acceptance';
const erased = state + '/fixture-erased';
const phase = await exists(erased) ? 'erased' : await exists(state + '/fixture-action.json') ? 'check' : 'prepare';
const boot = (await readFile('/proc/sys/kernel/random/boot_id', 'utf8')).trim();
console.log('fixture-boot', phase, boot);
console.log('fixture-machine', (await readFile('/etc/machine-id', 'utf8')).trim());
assert.equal(await exists('/data/worker.lock'), false, 'stale lock at VM startup');
const key = 'cloud-fixture-key-never-a-user-credential-7281';
const namespace = 'c'.repeat(64);
if (phase !== 'erased') {
  process.env.AURORA_FIXTURE_PHASE = phase;
  await import('./cloud-browser-live.mjs');
}
if (phase === 'prepare') {
  // Keep the real process lock open until the harness cuts power to this guest.
  await createWorker({ key, dataDir: '/data' });
  execFileSync('sync', ['-f', '/data']);
} else {
  const worker = await createWorker({ key, dataDir: state });
  try {
    if (phase === 'check') {
      const ack = await worker.purge({ namespace, nonce: 'fixture-volume-erasure-001' });
      assert.equal(ack.status, 'purged');
      await writeFile(erased, 'fixture only', { mode: 0o600 });
    } else {
      await assert.rejects(worker.command({ kind: 'status', namespace, profile: 'bot-live-fixture',
        actor: 'owner', actorId: 'fixture-owner' }), { code: 'namespace_purged' });
      assert.equal(await exists(state + '/profiles/' + namespace), false);
    }
  } finally { await worker.close(); }
}
console.log('fixture-pass', phase);
createServer((_request, response) => response.end('ready')).listen(8080);
