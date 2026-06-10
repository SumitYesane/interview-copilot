let whisperPipeline = null;
let isLoading = false;

function pcm16ToFloat32(base64Audio) {
    const pcm16Buffer = Buffer.from(base64Audio, 'base64');
    const samples = pcm16Buffer.length / 2;
    const float32 = new Float32Array(samples);

    for (let i = 0; i < samples; i++) {
        float32[i] = pcm16Buffer.readInt16LE(i * 2) / 32768;
    }

    return float32;
}

async function loadWhisperPipeline(modelName) {
    if (whisperPipeline) return whisperPipeline;
    if (isLoading) {
        while (isLoading) {
            await new Promise(resolve => setTimeout(resolve, 100));
        }
        return whisperPipeline;
    }

    isLoading = true;
    try {
        const { pipeline, env } = await import('@huggingface/transformers');
        const path = require('path');
        const os = require('os');
        env.cacheDir = path.join(os.homedir(), 'AppData', 'Roaming', 'interview-copilot-config', 'whisper-models');
        whisperPipeline = await pipeline('automatic-speech-recognition', modelName, {
            device: 'cpu',
        });
        return whisperPipeline;
    } finally {
        isLoading = false;
    }
}

async function transcribe(message) {
    const model = message.model || 'Xenova/whisper-small';
    const pipeline = await loadWhisperPipeline(model);
    const float32Audio = pcm16ToFloat32(message.audio);
    const result = await pipeline(float32Audio, {
        sampling_rate: 16000,
        language: 'en',
        task: 'transcribe',
    });

    return result.text?.trim() || '';
}

let buffer = '';

process.stdin.setEncoding('utf8');
process.stdin.on('data', chunk => {
    buffer += chunk;

    let newlineIndex = buffer.indexOf('\n');
    while (newlineIndex !== -1) {
        const line = buffer.slice(0, newlineIndex);
        buffer = buffer.slice(newlineIndex + 1);

        if (line.trim()) {
            handleLine(line);
        }

        newlineIndex = buffer.indexOf('\n');
    }
});

async function handleLine(line) {
    let message;
    try {
        message = JSON.parse(line);
        const text = await transcribe(message);
        process.stdout.write(JSON.stringify({ id: message.id, success: true, text }) + '\n');
    } catch (error) {
        process.stdout.write(
            JSON.stringify({
                id: message?.id,
                success: false,
                error: error.message,
            }) + '\n'
        );
    }
}
