if (require('electron-squirrel-startup')) {
    process.exit(0);
}

const { app, BrowserWindow, shell, ipcMain } = require('electron');
const { createWindow, updateGlobalShortcuts } = require('./utils/window');
const { setupGeminiIpcHandlers, stopMacOSAudioCapture, sendToRenderer } = require('./utils/gemini');
const storage = require('./storage');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

const geminiSessionRef = { current: null };
let mainWindow = null;
let backendProcess = null;

function writeAppLog(message) {
    try {
        const logPath = path.join(__dirname, '..', 'app-runtime.log');
        fs.appendFileSync(logPath, `${new Date().toISOString()} ${message}\n`, 'utf8');
    } catch (error) {
        console.error('Could not write app runtime log:', error.message);
    }
}

function writeBackendLog(message) {
    writeAppLog(`[backend] ${message}`);
}

process.on('uncaughtException', error => {
    writeAppLog(`[uncaughtException] ${error.stack || error.message}`);
    console.error(error);
});

process.on('unhandledRejection', reason => {
    const message = reason instanceof Error ? reason.stack || reason.message : String(reason);
    writeAppLog(`[unhandledRejection] ${message}`);
    console.error(reason);
});

function spawnBackend(command, args) {
    writeBackendLog(`Starting backend with: ${command} ${args.join(' ')}`);

    const child = spawn(command, args, {
        cwd: path.join(__dirname, '..'),
        stdio: 'pipe',
        windowsHide: true,
        env: { ...process.env, PYTHONUNBUFFERED: '1' },
    });

    child.stdout.on('data', data => {
        const message = data.toString().trim();
        console.log(`[backend] ${message}`);
        writeBackendLog(`[stdout] ${message}`);
    });

    child.stderr.on('data', data => {
        const message = data.toString().trim();
        console.error(`[backend] ${message}`);
        writeBackendLog(`[stderr] ${message}`);
    });

    return child;
}

function launchBackendProcess(command, args) {
    const child = spawnBackend(command, args);

    child.on('error', error => {
        console.error('Failed to start local backend:', error.message);
        writeBackendLog(`Backend start error: ${error.message}`);

        if (backendProcess === child) {
            backendProcess = null;
        }

        if (command !== 'py') {
            writeBackendLog('Retrying backend startup with py -3');
            backendProcess = launchBackendProcess('py', ['-3', ...args]);
        }
    });

    child.on('close', code => {
        console.log('Local backend exited with code:', code);
        writeBackendLog(`Backend exited with code: ${code}`);
        if (backendProcess === child) {
            backendProcess = null;
        }
    });

    return child;
}

async function backendHealthCheck() {
    return new Promise(resolve => {
        const http = require('http');
        const request = http.request(
            {
                hostname: '127.0.0.1',
                port: 8000,
                path: '/health',
                method: 'GET',
                timeout: 1000,
            },
            response => {
                response.resume();
                resolve(response.statusCode >= 200 && response.statusCode < 300);
            }
        );
        request.on('timeout', () => {
            request.destroy();
            resolve(false);
        });
        request.on('error', () => resolve(false));
        request.end();
    });
}

async function startLocalBackend() {
    if (backendProcess) {
        return;
    }

    if (await backendHealthCheck()) {
        writeBackendLog('Backend already healthy on 127.0.0.1:8000');
        return;
    }

    const backendArgs = ['-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', '8000'];
    backendProcess = launchBackendProcess(process.env.PYTHON || 'python', backendArgs);
}

function stopLocalBackend() {
    if (backendProcess) {
        backendProcess.kill();
        backendProcess = null;
    }
}

function createMainWindow() {
    mainWindow = createWindow(sendToRenderer, geminiSessionRef);
    mainWindow.webContents.on('render-process-gone', (event, details) => {
        writeAppLog(`[render-process-gone] ${JSON.stringify(details)}`);
    });
    mainWindow.webContents.on('did-fail-load', (event, errorCode, errorDescription) => {
        writeAppLog(`[did-fail-load] ${errorCode} ${errorDescription}`);
    });
    return mainWindow;
}

app.whenReady().then(async () => {
    // Initialize storage (checks version, resets if needed)
    storage.initializeStorage();
    startLocalBackend();

    // Trigger screen recording permission prompt on macOS if not already granted
    if (process.platform === 'darwin') {
        const { desktopCapturer } = require('electron');
        desktopCapturer.getSources({ types: ['screen'] }).catch(() => {});
    }

    createMainWindow();
    setupGeminiIpcHandlers(geminiSessionRef);
    setupStorageIpcHandlers();
    setupGeneralIpcHandlers();
});

app.on('window-all-closed', () => {
    stopMacOSAudioCapture();
    stopLocalBackend();
    if (process.platform !== 'darwin') {
        app.quit();
    }
});

app.on('before-quit', () => {
    stopMacOSAudioCapture();
    stopLocalBackend();
});

app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
        createMainWindow();
    }
});

function setupStorageIpcHandlers() {
    // ============ CONFIG ============
    ipcMain.handle('storage:get-config', async () => {
        try {
            return { success: true, data: storage.getConfig() };
        } catch (error) {
            console.error('Error getting config:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:set-config', async (event, config) => {
        try {
            storage.setConfig(config);
            return { success: true };
        } catch (error) {
            console.error('Error setting config:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:update-config', async (event, key, value) => {
        try {
            storage.updateConfig(key, value);
            return { success: true };
        } catch (error) {
            console.error('Error updating config:', error);
            return { success: false, error: error.message };
        }
    });

    // ============ CREDENTIALS ============
    ipcMain.handle('storage:get-credentials', async () => {
        try {
            return { success: true, data: storage.getCredentials() };
        } catch (error) {
            console.error('Error getting credentials:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:set-credentials', async (event, credentials) => {
        try {
            storage.setCredentials(credentials);
            return { success: true };
        } catch (error) {
            console.error('Error setting credentials:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:get-api-key', async () => {
        try {
            return { success: true, data: storage.getApiKey() };
        } catch (error) {
            console.error('Error getting API key:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:set-api-key', async (event, apiKey) => {
        try {
            storage.setApiKey(apiKey);
            return { success: true };
        } catch (error) {
            console.error('Error setting API key:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:get-groq-api-key', async () => {
        try {
            return { success: true, data: storage.getGroqApiKey() };
        } catch (error) {
            console.error('Error getting Groq API key:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:set-groq-api-key', async (event, groqApiKey) => {
        try {
            storage.setGroqApiKey(groqApiKey);
            return { success: true };
        } catch (error) {
            console.error('Error setting Groq API key:', error);
            return { success: false, error: error.message };
        }
    });

    // ============ PREFERENCES ============
    ipcMain.handle('storage:get-preferences', async () => {
        try {
            return { success: true, data: storage.getPreferences() };
        } catch (error) {
            console.error('Error getting preferences:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:set-preferences', async (event, preferences) => {
        try {
            storage.setPreferences(preferences);
            return { success: true };
        } catch (error) {
            console.error('Error setting preferences:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:update-preference', async (event, key, value) => {
        try {
            storage.updatePreference(key, value);
            return { success: true };
        } catch (error) {
            console.error('Error updating preference:', error);
            return { success: false, error: error.message };
        }
    });

    // ============ KEYBINDS ============
    ipcMain.handle('storage:get-keybinds', async () => {
        try {
            return { success: true, data: storage.getKeybinds() };
        } catch (error) {
            console.error('Error getting keybinds:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:set-keybinds', async (event, keybinds) => {
        try {
            storage.setKeybinds(keybinds);
            return { success: true };
        } catch (error) {
            console.error('Error setting keybinds:', error);
            return { success: false, error: error.message };
        }
    });

    // ============ HISTORY ============
    ipcMain.handle('storage:get-all-sessions', async () => {
        try {
            return { success: true, data: storage.getAllSessions() };
        } catch (error) {
            console.error('Error getting sessions:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:get-session', async (event, sessionId) => {
        try {
            return { success: true, data: storage.getSession(sessionId) };
        } catch (error) {
            console.error('Error getting session:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:save-session', async (event, sessionId, data) => {
        try {
            storage.saveSession(sessionId, data);
            return { success: true };
        } catch (error) {
            console.error('Error saving session:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:delete-session', async (event, sessionId) => {
        try {
            storage.deleteSession(sessionId);
            return { success: true };
        } catch (error) {
            console.error('Error deleting session:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('storage:delete-all-sessions', async () => {
        try {
            storage.deleteAllSessions();
            return { success: true };
        } catch (error) {
            console.error('Error deleting all sessions:', error);
            return { success: false, error: error.message };
        }
    });

    // ============ LIMITS ============
    ipcMain.handle('storage:get-today-limits', async () => {
        try {
            return { success: true, data: storage.getTodayLimits() };
        } catch (error) {
            console.error('Error getting today limits:', error);
            return { success: false, error: error.message };
        }
    });

    // ============ CLEAR ALL ============
    ipcMain.handle('storage:clear-all', async () => {
        try {
            storage.clearAllData();
            return { success: true };
        } catch (error) {
            console.error('Error clearing all data:', error);
            return { success: false, error: error.message };
        }
    });
}

function setupGeneralIpcHandlers() {
    ipcMain.handle('get-app-version', async () => {
        return app.getVersion();
    });

    ipcMain.handle('quit-application', async event => {
        try {
            stopMacOSAudioCapture();
            app.quit();
            return { success: true };
        } catch (error) {
            console.error('Error quitting application:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.handle('open-external', async (event, url) => {
        try {
            await shell.openExternal(url);
            return { success: true };
        } catch (error) {
            console.error('Error opening external URL:', error);
            return { success: false, error: error.message };
        }
    });

    ipcMain.on('update-keybinds', (event, newKeybinds) => {
        if (mainWindow) {
            // Also save to storage
            storage.setKeybinds(newKeybinds);
            updateGlobalShortcuts(newKeybinds, mainWindow, sendToRenderer, geminiSessionRef);
        }
    });

    // Debug logging from renderer
    ipcMain.on('log-message', (event, msg) => {
        console.log(msg);
        writeAppLog(msg);
    });
}
