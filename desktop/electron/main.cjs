const { app, BrowserWindow, dialog } = require('electron');
const { spawn } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const http = require('node:http');

let server = null;
let mainWindow = null;
let stopping = false;

function javaExecutable() {
  if (app.isPackaged) {
    const runtime = path.join(process.resourcesPath, 'cedar', 'runtime', 'bin',
      process.platform === 'win32' ? 'java.exe' : 'java');
    if (!fs.existsSync(runtime)) throw new Error('Bundled Java runtime is missing.');
    return runtime;
  }
  if (process.env.CEDAR_JAVA_HOME) {
    return path.join(process.env.CEDAR_JAVA_HOME, 'bin',
      process.platform === 'win32' ? 'java.exe' : 'java');
  }
  return 'java';
}

function paths() {
  if (app.isPackaged) {
    const root = path.join(process.resourcesPath, 'cedar');
    return {
      cwd: root,
      assets: path.join(root, 'web'),
      classpath: path.join(root, 'cedar-server.jar')
    };
  }
  const root = path.resolve(__dirname, '..', '..');
  return { cwd: root, assets: path.join(root, 'desktop', 'dist'), classpath: path.join(root, 'build', 'classes') };
}

function startJava() {
  const p = paths();
  if (!fs.existsSync(p.classpath)) throw new Error('Java classes are not built. Run scripts/build.cmd first.');
  if (!fs.existsSync(p.assets)) throw new Error('Frontend is not built. Run npm run build in desktop first.');
  return new Promise((resolve, reject) => {
    let settled = false;
    let output = '';
    server = spawn(javaExecutable(), ['--add-modules', 'jdk.httpserver', '-cp', p.classpath,
      'cedar.DesktopServer', '--root', p.cwd, '--assets', p.assets, '--port', '0'], {
      cwd: p.cwd, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe']
    });
    const fail = (err) => { if (!settled) { settled = true; reject(err); } };
    server.on('error', fail);
    server.on('exit', (code) => fail(new Error('Java service exited with code ' + code)));
    server.stdout.on('data', (data) => {
      output += data.toString();
      const match = output.match(/CEDAR_READY (\d+)/);
      if (match && !settled) { settled = true; resolve(Number(match[1])); }
    });
    server.stderr.on('data', (data) => { console.error(data.toString()); });
  });
}

async function main() {
  try {
    const port = await startJava();
    mainWindow = new BrowserWindow({
      width: 1450, height: 900, minWidth: 960, minHeight: 680,
      backgroundColor: '#edf2f8',
      webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true }
    });
    await mainWindow.loadURL('http://127.0.0.1:' + port);
    mainWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    mainWindow.webContents.on('will-navigate', (event, url) => {
      if (!url.startsWith('http://127.0.0.1:' + port + '/')) event.preventDefault();
    });
  } catch (error) {
    dialog.showErrorBox('Cedar Campus could not start', error.message);
    app.quit();
  }
}

app.whenReady().then(main);
app.on('window-all-closed', () => app.quit());
app.on('before-quit', () => {
  if (stopping) return;
  stopping = true;
  if (server && !server.killed) server.kill();
});
