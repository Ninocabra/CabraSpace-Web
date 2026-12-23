// perfil_chrome.mjs - starts the headless Chrome of a test with a throwaway profile and makes sure that profile (~100 MB) does not stay in %TEMP%.
//   const { proc, cerrar } = lanzar('cielo-', CHROME, args);   ...   await cerrar();
// Chrome holds its files for a while after it is told to die, so the delete is retried. cerrar() is for the normal end; a script that leaves without it
// (uncaught error, process.exit, Ctrl+C) gets the same done synchronously on the way out. A kill from outside (taskkill /F, a tool's timeout) cannot be
// caught from here. Only this process tree (by PID) and this folder are touched. It never changes the exit code; if the folder stays, it says where.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const PLAZO = 8000, PASO = 100;     // ms: how long the delete is retried, and how often

export function lanzar(prefijo, exe, args, { plazo = PLAZO } = {}) {
  const perfil = mkdtempSync(join(tmpdir(), prefijo));
  let proc, hecho = false, causa = '';
  const vivo = () => proc?.pid && proc.exitCode === null && proc.signalCode === null;
  // the whole tree while the parent is still there to name it: its children hold files of the profile too
  const matar = () => {
    if (!vivo()) return;
    if (process.platform !== 'win32' || spawnSync('taskkill', ['/PID', String(proc.pid), '/T', '/F'], { stdio: 'ignore', timeout: 5000 }).status !== 0) proc.kill('SIGKILL');
  };
  const borrar = () => {
    try { rmSync(perfil, { recursive: true, force: true }); } catch (e) { causa = e.code || e.message; }
    return !existsSync(perfil);
  };
  const fin = ok => {
    hecho = true;
    process.off('exit', alSalir);
    for (const s of SENALES) process.off(s, alCortar);
    if (!ok) console.error(`AVISO: el perfil temporal de Chrome no se ha podido borrar (${causa}): ${perfil}`);
  };
  const alSalir = () => {
    if (hecho) return;
    matar();
    const pausa = new Int32Array(new SharedArrayBuffer(4)), hasta = Date.now() + plazo;
    let ok = borrar();
    while (!ok && Date.now() < hasta) { Atomics.wait(pausa, 0, 0, PASO); ok = borrar(); }
    fin(ok);
  };
  const SENALES = ['SIGINT', 'SIGTERM', 'SIGHUP', 'SIGBREAK'];
  // the signal is sent again only by the last one listening (each running Chrome has its own); Windows cannot send SIGHUP or SIGBREAK
  const alCortar = s => { alSalir(); if (!process.listenerCount(s)) process.kill(process.pid, process.platform === 'win32' ? 'SIGTERM' : s); };
  process.on('exit', alSalir);
  for (const s of SENALES) process.once(s, alCortar);
  proc = spawn(exe, [...args, `--user-data-dir=${perfil}`], { stdio: 'ignore' });
  let cierre;
  async function cerrar_() {
    if (vivo()) {
      const fuera = new Promise(r => proc.once('exit', r));
      matar();
      await Promise.race([fuera, new Promise(r => setTimeout(r, 3000).unref())]);
    }
    const hasta = Date.now() + plazo;
    let ok = borrar();
    while (!ok && Date.now() < hasta) { await new Promise(r => setTimeout(r, PASO)); ok = borrar(); }
    if (!hecho) fin(ok);
  }
  return { proc, perfil, cerrar: () => cierre ||= cerrar_() };
}
