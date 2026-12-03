import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const exporter = fileURLToPath(new URL('../../scripts/make_icon.py', import.meta.url));
const windows = process.platform === 'win32';
execFileSync(windows ? 'py' : 'python3', windows ? ['-3', exporter] : [exporter], { stdio: 'inherit' });
