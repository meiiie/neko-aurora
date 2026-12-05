import assert from 'node:assert/strict';
import { test } from 'node:test';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { workspaceURL } from '../www/host.js';

test('workspace URLs keep the HTTPS origin and discard no credentials or deep-link data', () => {
  assert.equal(workspaceURL(' https://AuRoRa.test.:8443/app '), 'https://aurora.test:8443/app/');
  for (const bad of ['http://aurora.test', 'https://u:p@aurora.test', 'https://aurora.test/?secret=1',
    'https://aurora.test/#code', 'https://aurora.test/a', 'https://localhost', 'https://127.1',
    'https://[::1]', 'https://aurora.example.invalid', 'https://a&b.test']) {
    assert.throws(() => workspaceURL(bad));
  }
});

test('pinning and returning to portable mode updates the native allowlist and retry target together', t => {
  const root = fileURLToPath(new URL('../', import.meta.url));
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aurora-ios-'));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const plist = 'ios/App/App/Info.plist';
  for (const file of ['capacitor.config.json', plist, 'www/connection.js']) {
    fs.mkdirSync(path.dirname(path.join(tmp, file)), { recursive: true });
    fs.copyFileSync(path.join(root, file), path.join(tmp, file));
  }
  const run = (url, ...args) => spawnSync(process.execPath, [path.join(root, 'scripts/set-url.mjs'), ...args],
    { cwd: tmp, env: { ...process.env, AURORA_IOS_URL: url } }).status;
  const read = file => fs.readFileSync(path.join(tmp, file), 'utf8');
  assert.equal(run('https://aurora.test:8443'), 0);
  const pinned = JSON.parse(read('capacitor.config.json')).server.url;
  assert.equal(pinned, 'https://aurora.test:8443/app/');
  assert.match(read(plist), /<string>aurora\.test<\/string>/);
  assert.match(read(plist), /<string>localhost<\/string>/);
  assert.ok(read('www/connection.js').includes(pinned));
  assert.notEqual(run('https://user:pass@aurora.test'), 0);
  assert.equal(JSON.parse(read('capacitor.config.json')).server.url, pinned);
  assert.equal(run('', '--portable'), 0);
  assert.equal(JSON.parse(read('capacitor.config.json')).server.url, undefined);
  assert.doesNotMatch(read(plist) + read('www/connection.js'), /aurora\.test/);
  assert.match(read(plist), /<key>WKAppBoundDomains<\/key>\s*<array>\s*<string>localhost<\/string>\s*<\/array>/);
});
