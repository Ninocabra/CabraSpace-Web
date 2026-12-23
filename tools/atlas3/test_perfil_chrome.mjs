#!/usr/bin/env node
// test_perfil_chrome.mjs - perfil_chrome.mjs on its own: does the throwaway profile go away? (Windows, no server needed, about 20 s.)
//   node tools/atlas3/test_perfil_chrome.mjs        exit code 0 = everything passes
// Every case is a child script with a TEMP of its own, so what is left in it is exactly what that script left. Cases with a real Chrome, and cases
// with a stand-in (this same node) to force what Chrome only does now and then: a file held for a while, a grandchild that would outlive its parent.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const CHROME = process.env.CHROME_REAL || process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const [papel, fin, extra] = process.argv.slice(2);

if (papel === '--caso') {   // ---------- the child: one script that uses lanzar() and ends in one way
  const { lanzar } = await import('./perfil_chrome.mjs');
  const falso = process.env.FALSO, nieto = `require('child_process').spawn(process.execPath,['-e','setTimeout(()=>{},20000)'],{cwd:process.argv[1].split('=')[1],detached:true,stdio:'ignore'});`;
  const c = falso
    ? lanzar('prueba-', process.execPath, ['-e', (falso === 'nieto' ? nieto : '') + 'setTimeout(()=>{},20000)', '--'], { plazo: +process.env.PLAZO || undefined })
    : lanzar('prueba-', extra === 'sinchrome' ? 'C:/noexiste/chrome.exe' : CHROME, ['--headless=new', '--no-first-run', 'about:blank']);
  if (extra !== 'sinchrome') await sleep(falso ? 500 : 1500);
  else await sleep(200);   // the spawn error arrives here and ends the script
  if (extra > 0) {   // another process opens a file of the profile without sharing it, for `extra` ms
    const f = join(c.perfil, 'retenido.bin');
    writeFileSync(f, 'x');
    const h = spawn('powershell', ['-NoProfile', '-Command', `$f=[IO.File]::Open($env:RETENIDO,'Open','ReadWrite','None'); 'cogido'; Start-Sleep -Milliseconds ${+extra}; $f.Close()`], { env: { ...process.env, RETENIDO: f }, stdio: ['ignore', 'pipe', 'inherit'] });
    await new Promise(r => h.stdout.once('data', r));
    h.unref(); h.stdout.destroy();
  }
  const t0 = Date.now();
  process.on('exit', () => console.log(`CIERRE ${Date.now() - t0}`));
  if (fin === 'cerrar') {
    await c.cerrar(); await c.cerrar();
    if (c.proc.pid && c.proc.exitCode === null && c.proc.signalCode === null) console.log('SIGUE VIVO: cerrar() came back before the process had ended');
    console.log(`CERRADO ${Date.now() - t0}`); process.exit(0); }
  if (fin === 'lanza') throw new Error('failure on purpose');
  if (fin === 'sale') process.exit(3);
  // a signal cannot be sent to another process on Windows, so it is emitted; the re-send at the end is real and ends the script
  if (fin === 'corta') {
    const d = lanzar('prueba-', CHROME, ['--headless=new', '--no-first-run', 'about:blank']);
    await sleep(1500);
    process.emit(extra, extra);
    await sleep(500);
    console.log(`SIGUE VIVO ${d.perfil}`);
    process.exit(9);
  }
} else {                     // ---------- the battery
  let mal = 0;
  const raiz = mkdtempSync(join(tmpdir(), 'testperfil-'));
  async function caso(nombre, fin, { extra = '', falso = '', plazo = '', codigo = 0, queda = 0, aviso = false, maxMs = 0 } = {}) {
    const tmp = join(raiz, String(Math.random()).slice(2, 8));
    mkdirSync(tmp);
    const p = spawn(process.execPath, [fileURLToPath(import.meta.url), '--caso', fin, extra], { env: { ...process.env, TEMP: tmp, TMP: tmp, TMPDIR: tmp, FALSO: falso, PLAZO: plazo }, stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '';
    p.stdout.on('data', d => out += d); p.stderr.on('data', d => out += d);
    const reloj = setTimeout(() => p.kill(), 30000);   // a case that hangs is a failure, not a wait
    const code = await new Promise(r => p.on('close', r));
    clearTimeout(reloj);
    await sleep(700);   // nothing comes back after the delete
    const quedan = existsSync(tmp) ? readdirSync(tmp).filter(d => d.startsWith('prueba-')) : [];
    const ms = +(out.match(/CERRADO (\d+)/) || [])[1];
    const ok = !/SIGUE VIVO|ENOSYS/.test(out) && code === codigo && quedan.length === queda && /AVISO: el perfil/.test(out) === aviso && (!aviso || out.includes(quedan[0])) && (!maxMs || ms < maxMs);
    if (!ok) mal++;
    console.log(`${ok ? 'ok   ' : 'FALLO'} ${nombre}: exit ${code}, ${quedan.length} left${ms >= 0 ? `, closed in ${ms} ms` : ''}${/AVISO/.test(out) ? ', warned' : ''}${ok ? '' : '\n' + out}`);
  }
  await caso('Chrome, normal end', 'cerrar', { maxMs: 1500 });
  await caso('Chrome, uncaught error', 'lanza', { codigo: 1 });
  await caso('Chrome, process.exit(3)', 'sale', { codigo: 3 });
  await caso('two Chromes, Ctrl+C', 'corta', { extra: 'SIGINT', codigo: 1 });
  await caso('two Chromes, Ctrl+Break', 'corta', { extra: 'SIGBREAK', codigo: 1 });
  await caso('Chrome does not start', 'cerrar', { extra: 'sinchrome', codigo: 1 });
  await caso('nothing held: back only when the process has ended', 'cerrar', { falso: 'si' });
  await caso('a file held 2 s, normal end', 'cerrar', { extra: '2000', falso: 'si' });
  await caso('a file held 2 s, uncaught error', 'lanza', { extra: '2000', falso: 'si', codigo: 1 });
  await caso('a grandchild that would outlive its parent, normal end', 'cerrar', { falso: 'nieto' });
  await caso('a grandchild that would outlive its parent, process.exit(3)', 'sale', { falso: 'nieto', codigo: 3 });
  await caso('held for longer than it waits: says so, same exit code', 'cerrar', { extra: '6000', falso: 'si', plazo: '800', queda: 1, aviso: true });
  await caso('the same on the way out', 'sale', { extra: '6000', falso: 'si', plazo: '800', codigo: 3, queda: 1, aviso: true });
  await sleep(2000);
  try { rmSync(raiz, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 }); } catch (e) { console.log(`left behind (${e.code}): ${raiz}`); }
  console.log(mal ? `\n${mal} FALLOS` : '\nTODO BIEN');
  process.exit(mal ? 1 : 0);
}
