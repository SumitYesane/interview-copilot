const { Ollama } = require('ollama');
const { spawn } = require('child_process');
const path = require('path');
const { getSystemPrompt } = require('./prompts');
const { sendToRenderer, initializeNewSession, saveConversationTurn } = require('./gemini');

// ── State ──

let ollamaClient = null;
let ollamaModel = null;
let localConversationHistory = [];
let currentSystemPrompt = null;
let isLocalActive = false;
let speechResponseHandler = null;
let activeWhisperModel = 'Xenova/whisper-tiny';
let transcriptionWorker = null;
let transcriptionWorkerBuffer = '';
let transcriptionRequestId = 0;
const pendingTranscriptions = new Map();

// VAD state
let isSpeaking = false;
let speechBuffers = [];
let silenceFrameCount = 0;
let speechFrameCount = 0;
let speechChunkCount = 0;
let forcedSegmentBuffers = [];
let forcedSegmentChunkCount = 0;
let isTranscribingSegment = false;

// VAD configuration
const VAD_MODES = {
    NORMAL: { energyThreshold: 0.01, speechFramesRequired: 3, silenceFramesRequired: 30 },
    LOW_BITRATE: { energyThreshold: 0.008, speechFramesRequired: 4, silenceFramesRequired: 35 },
    AGGRESSIVE: { energyThreshold: 0.015, speechFramesRequired: 2, silenceFramesRequired: 20 },
    VERY_AGGRESSIVE: { energyThreshold: 0.02, speechFramesRequired: 2, silenceFramesRequired: 15 },
    FAST_SPEAKER: { energyThreshold: 0.0025, speechFramesRequired: 1, silenceFramesRequired: 5, maxSpeechFrames: 35 },
};
let vadConfig = VAD_MODES.FAST_SPEAKER;

// Audio resampling buffer
let resampleRemainder = Buffer.alloc(0);

// ── Audio Resampling (24kHz → 16kHz) ──

function resample24kTo16k(inputBuffer) {
    // Combine with any leftover samples from previous call
    const combined = Buffer.concat([resampleRemainder, inputBuffer]);
    const inputSamples = Math.floor(combined.length / 2); // 16-bit = 2 bytes per sample
    // Ratio: 16000/24000 = 2/3, so for every 3 input samples we produce 2 output samples
    const outputSamples = Math.floor((inputSamples * 2) / 3);
    const outputBuffer = Buffer.alloc(outputSamples * 2);

    for (let i = 0; i < outputSamples; i++) {
        // Map output sample index to input position
        const srcPos = (i * 3) / 2;
        const srcIndex = Math.floor(srcPos);
        const frac = srcPos - srcIndex;

        const s0 = combined.readInt16LE(srcIndex * 2);
        const s1 = srcIndex + 1 < inputSamples ? combined.readInt16LE((srcIndex + 1) * 2) : s0;
        const interpolated = Math.round(s0 + frac * (s1 - s0));
        outputBuffer.writeInt16LE(Math.max(-32768, Math.min(32767, interpolated)), i * 2);
    }

    // Store remainder for next call
    const consumedInputSamples = Math.ceil((outputSamples * 3) / 2);
    const remainderStart = consumedInputSamples * 2;
    resampleRemainder = remainderStart < combined.length ? combined.slice(remainderStart) : Buffer.alloc(0);

    return outputBuffer;
}

// ── VAD (Voice Activity Detection) ──

function calculateRMS(pcm16Buffer) {
    const samples = pcm16Buffer.length / 2;
    if (samples === 0) return 0;
    let sumSquares = 0;
    for (let i = 0; i < samples; i++) {
        const sample = pcm16Buffer.readInt16LE(i * 2) / 32768;
        sumSquares += sample * sample;
    }
    return Math.sqrt(sumSquares / samples);
}

function finishSpeechSegment(reason) {
    if (!isSpeaking || speechBuffers.length === 0) return;

    isSpeaking = false;
    console.log('[LocalAI] Speech ended:', reason, 'chunks:', speechBuffers.length);
    sendToRenderer('update-status', 'Transcribing...');

    const audioData = Buffer.concat(speechBuffers);
    speechBuffers = [];
    speechChunkCount = 0;
    silenceFrameCount = 0;
    speechFrameCount = 0;
    handleSpeechEnd(audioData);
}

function processForcedSegment(pcm16kBuffer) {
    forcedSegmentBuffers.push(Buffer.from(pcm16kBuffer));
    forcedSegmentChunkCount++;

    if (forcedSegmentChunkCount < 20 || isTranscribingSegment) {
        return;
    }

    const audioData = Buffer.concat(forcedSegmentBuffers);
    forcedSegmentBuffers = [];
    forcedSegmentChunkCount = 0;
    sendToRenderer('update-status', 'Transcribing speaker audio...');
    handleSpeechEnd(audioData);
}

function processVAD(pcm16kBuffer) {
    const rms = calculateRMS(pcm16kBuffer);
    const isVoice = rms > vadConfig.energyThreshold;

    if (isVoice) {
        speechFrameCount++;
        silenceFrameCount = 0;

        if (!isSpeaking && speechFrameCount >= vadConfig.speechFramesRequired) {
            isSpeaking = true;
            speechChunkCount = 0;
            speechBuffers = [];
            console.log('[LocalAI] Speech started (RMS:', rms.toFixed(4), ')');
            sendToRenderer('update-status', 'Listening... (speech detected)');
        }
    } else {
        silenceFrameCount++;
        speechFrameCount = 0;

        if (isSpeaking && silenceFrameCount >= vadConfig.silenceFramesRequired) {
            finishSpeechSegment('silence');
            return;
        }
    }

    // Accumulate audio during speech
    if (isSpeaking) {
        speechBuffers.push(Buffer.from(pcm16kBuffer));
        speechChunkCount++;
        if (speechChunkCount >= vadConfig.maxSpeechFrames) {
            finishSpeechSegment('max duration');
        }
    }
}

// ── Whisper Transcription ──

function rejectPendingTranscriptions(error) {
    for (const pending of pendingTranscriptions.values()) {
        clearTimeout(pending.timeout);
        pending.reject(error);
    }
    pendingTranscriptions.clear();
}

function handleWorkerLine(line) {
    let message;
    try {
        message = JSON.parse(line);
    } catch (error) {
        console.error('[LocalAI] Invalid transcription worker message:', line);
        return;
    }

    const pending = pendingTranscriptions.get(message.id);
    if (!pending) return;

    clearTimeout(pending.timeout);
    pendingTranscriptions.delete(message.id);
    sendToRenderer('whisper-downloading', false);

    if (message.success) {
        pending.resolve(message.text || '');
    } else {
        pending.reject(new Error(message.error || 'Transcription failed'));
    }
}

function ensureTranscriptionWorker() {
    if (transcriptionWorker && !transcriptionWorker.killed) {
        return transcriptionWorker;
    }

    const workerPath = path.join(__dirname, 'transcription-worker.js');
    const nodeExecutable = process.env.npm_node_execpath || process.env.NODE || 'node';
    transcriptionWorkerBuffer = '';
    transcriptionWorker = spawn(nodeExecutable, [workerPath], {
        cwd: path.join(__dirname, '..', '..'),
        stdio: ['pipe', 'pipe', 'pipe'],
        windowsHide: true,
    });

    transcriptionWorker.stdout.on('data', data => {
        transcriptionWorkerBuffer += data.toString();
        let newlineIndex = transcriptionWorkerBuffer.indexOf('\n');
        while (newlineIndex !== -1) {
            const line = transcriptionWorkerBuffer.slice(0, newlineIndex);
            transcriptionWorkerBuffer = transcriptionWorkerBuffer.slice(newlineIndex + 1);
            if (line.trim()) {
                handleWorkerLine(line);
            }
            newlineIndex = transcriptionWorkerBuffer.indexOf('\n');
        }
    });

    transcriptionWorker.stderr.on('data', data => {
        console.error('[LocalAI transcription worker]', data.toString().trim());
    });

    transcriptionWorker.on('error', error => {
        console.error('[LocalAI] Transcription worker error:', error);
        rejectPendingTranscriptions(error);
        transcriptionWorker = null;
        sendToRenderer('whisper-downloading', false);
    });

    transcriptionWorker.on('close', code => {
        console.error('[LocalAI] Transcription worker exited with code:', code);
        rejectPendingTranscriptions(new Error(`Transcription worker exited with code ${code}`));
        transcriptionWorker = null;
        sendToRenderer('whisper-downloading', false);
    });

    return transcriptionWorker;
}

async function transcribeAudio(pcm16kBuffer) {
    const worker = ensureTranscriptionWorker();
    const id = ++transcriptionRequestId;
    const audio = pcm16kBuffer.toString('base64');

    sendToRenderer('whisper-downloading', true);
    sendToRenderer('update-status', 'Transcribing...');

    return new Promise((resolve, reject) => {
        const timeout = setTimeout(() => {
            pendingTranscriptions.delete(id);
            reject(new Error('Transcription timed out'));
        }, 120000);

        pendingTranscriptions.set(id, { resolve, reject, timeout });
        worker.stdin.write(JSON.stringify({ id, model: activeWhisperModel, audio }) + '\n');
    })
        .then(text => {
            console.log('[LocalAI] Transcription:', text);
            return text;
        })
        .catch(error => {
            console.error('[LocalAI] Transcription error:', error);
            sendToRenderer('update-status', 'Transcription failed: ' + error.message);
            return null;
        });
}

// ── Speech End Handler ──

async function handleSpeechEnd(audioData) {
    if (!isLocalActive) return;
    if (isTranscribingSegment) return;

    // Minimum audio length check (~0.5 seconds at 16kHz, 16-bit)
    if (audioData.length < 16000) {
        console.log('[LocalAI] Audio too short, skipping');
        sendToRenderer('update-status', 'Listening...');
        return;
    }

    isTranscribingSegment = true;
    let transcription = null;
    try {
        transcription = await transcribeAudio(audioData);
    } finally {
        isTranscribingSegment = false;
    }

    if (!transcription || transcription.trim() === '' || transcription.trim().length < 2) {
        console.log('[LocalAI] Empty transcription, skipping');
        sendToRenderer('update-status', 'Listening...');
        return;
    }

    sendToRenderer('update-status', 'Searching stored answers...');
    if (speechResponseHandler) {
        await speechResponseHandler(transcription);
    } else {
        await sendToOllama(transcription);
    }
}

// ── Ollama Chat ──

async function sendToOllama(transcription) {
    if (!ollamaClient || !ollamaModel) {
        console.error('[LocalAI] Ollama not configured');
        return;
    }

    console.log('[LocalAI] Sending to Ollama:', transcription.substring(0, 100) + '...');

    localConversationHistory.push({
        role: 'user',
        content: transcription.trim(),
    });

    // Keep history manageable
    if (localConversationHistory.length > 20) {
        localConversationHistory = localConversationHistory.slice(-20);
    }

    try {
        const messages = [
            { role: 'system', content: currentSystemPrompt || 'You are a helpful assistant.' },
            ...localConversationHistory,
        ];

        const response = await ollamaClient.chat({
            model: ollamaModel,
            messages,
            stream: true,
        });

        let fullText = '';
        let isFirst = true;

        for await (const part of response) {
            const token = part.message?.content || '';
            if (token) {
                fullText += token;
                sendToRenderer(isFirst ? 'new-response' : 'update-response', fullText);
                isFirst = false;
            }
        }

        if (fullText.trim()) {
            localConversationHistory.push({
                role: 'assistant',
                content: fullText.trim(),
            });

            saveConversationTurn(transcription, fullText);
        }

        console.log('[LocalAI] Ollama response completed');
        sendToRenderer('update-status', 'Listening...');
    } catch (error) {
        console.error('[LocalAI] Ollama error:', error);
        sendToRenderer('update-status', 'Ollama error: ' + error.message);
    }
}

// ── Public API ──

async function initializeLocalSession(ollamaHost, model, whisperModel, profile, customPrompt) {
    console.log('[LocalAI] Initializing local session:', { ollamaHost, model, whisperModel, profile });

    sendToRenderer('session-initializing', true);

    try {
        // Setup system prompt
        currentSystemPrompt = getSystemPrompt(profile, customPrompt, false);

        // Initialize Ollama client
        ollamaClient = new Ollama({ host: ollamaHost });
        ollamaModel = model;

        // Test Ollama connection
        try {
            await ollamaClient.list();
            console.log('[LocalAI] Ollama connection verified');
        } catch (error) {
            console.error('[LocalAI] Cannot connect to Ollama at', ollamaHost, ':', error.message);
            sendToRenderer('session-initializing', false);
            sendToRenderer('update-status', 'Cannot connect to Ollama at ' + ollamaHost);
            return false;
        }

        activeWhisperModel = whisperModel || activeWhisperModel;

        // Reset VAD state
        isSpeaking = false;
        speechBuffers = [];
        silenceFrameCount = 0;
        speechFrameCount = 0;
        resampleRemainder = Buffer.alloc(0);
        localConversationHistory = [];
        speechResponseHandler = sendToOllama;

        // Initialize conversation session
        initializeNewSession(profile, customPrompt);

        isLocalActive = true;
        sendToRenderer('session-initializing', false);
        sendToRenderer('update-status', 'Local AI ready - Listening...');

        console.log('[LocalAI] Session initialized successfully');
        return true;
    } catch (error) {
        console.error('[LocalAI] Initialization error:', error);
        sendToRenderer('session-initializing', false);
        sendToRenderer('update-status', 'Local AI error: ' + error.message);
        return false;
    }
}

async function initializeBackendTranscriptionSession(whisperModel, profile, customPrompt, onTranscript) {
    console.log('[LocalAI] Initializing backend transcription session:', { whisperModel, profile });

    sendToRenderer('session-initializing', true);

    try {
        activeWhisperModel = whisperModel || activeWhisperModel;
        isSpeaking = false;
        speechBuffers = [];
        silenceFrameCount = 0;
        speechFrameCount = 0;
        resampleRemainder = Buffer.alloc(0);
        localConversationHistory = [];
        speechResponseHandler = onTranscript;

        initializeNewSession(profile, customPrompt);

        isLocalActive = true;
        sendToRenderer('session-initializing', false);
        sendToRenderer('update-status', 'Local backend ready - Listening...');

        console.log('[LocalAI] Backend transcription session initialized successfully');
        return true;
    } catch (error) {
        console.error('[LocalAI] Backend transcription initialization error:', error);
        sendToRenderer('session-initializing', false);
        sendToRenderer('update-status', 'Transcription error: ' + error.message);
        return false;
    }
}

function processLocalAudio(monoChunk24k, options = {}) {
    if (!isLocalActive) return;

    // Resample from 24kHz to 16kHz
    const pcm16k = resample24kTo16k(monoChunk24k);
    if (pcm16k.length > 0) {
        if (options.forceSegment) {
            processForcedSegment(pcm16k);
        } else {
            processVAD(pcm16k);
        }
    }
}

function resetVoiceActivity() {
    isSpeaking = false;
    speechBuffers = [];
    silenceFrameCount = 0;
    speechFrameCount = 0;
    speechChunkCount = 0;
    forcedSegmentBuffers = [];
    forcedSegmentChunkCount = 0;
    isTranscribingSegment = false;
    resampleRemainder = Buffer.alloc(0);
}

function closeLocalSession() {
    console.log('[LocalAI] Closing local session');
    isLocalActive = false;
    resetVoiceActivity();
    localConversationHistory = [];
    ollamaClient = null;
    ollamaModel = null;
    currentSystemPrompt = null;
    speechResponseHandler = null;
    // Keep the transcription worker loaded to avoid reloading Whisper on next session.
}

function isLocalSessionActive() {
    return isLocalActive;
}

// ── Send text directly to Ollama (for manual text input) ──

async function sendLocalText(text) {
    if (!isLocalActive || !ollamaClient) {
        return { success: false, error: 'No active local session' };
    }

    try {
        await sendToOllama(text);
        return { success: true };
    } catch (error) {
        return { success: false, error: error.message };
    }
}

async function sendLocalImage(base64Data, prompt) {
    if (!isLocalActive || !ollamaClient) {
        return { success: false, error: 'No active local session' };
    }

    try {
        console.log('[LocalAI] Sending image to Ollama');
        sendToRenderer('update-status', 'Analyzing image...');

        const userMessage = {
            role: 'user',
            content: prompt,
            images: [base64Data],
        };

        // Store text-only version in history
        localConversationHistory.push({ role: 'user', content: prompt });

        if (localConversationHistory.length > 20) {
            localConversationHistory = localConversationHistory.slice(-20);
        }

        const messages = [
            { role: 'system', content: currentSystemPrompt || 'You are a helpful assistant.' },
            ...localConversationHistory.slice(0, -1),
            userMessage,
        ];

        const response = await ollamaClient.chat({
            model: ollamaModel,
            messages,
            stream: true,
        });

        let fullText = '';
        let isFirst = true;

        for await (const part of response) {
            const token = part.message?.content || '';
            if (token) {
                fullText += token;
                sendToRenderer(isFirst ? 'new-response' : 'update-response', fullText);
                isFirst = false;
            }
        }

        if (fullText.trim()) {
            localConversationHistory.push({ role: 'assistant', content: fullText.trim() });
            saveConversationTurn(prompt, fullText);
        }

        console.log('[LocalAI] Image response completed');
        sendToRenderer('update-status', 'Listening...');
        return { success: true, text: fullText, model: ollamaModel };
    } catch (error) {
        console.error('[LocalAI] Image error:', error);
        sendToRenderer('update-status', 'Ollama error: ' + error.message);
        return { success: false, error: error.message };
    }
}

module.exports = {
    initializeLocalSession,
    initializeBackendTranscriptionSession,
    processLocalAudio,
    resetVoiceActivity,
    closeLocalSession,
    isLocalSessionActive,
    sendLocalText,
    sendLocalImage,
};
