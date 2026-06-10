const { app, ipcMain } = require('electron');
const fs = require('fs');
const path = require('path');
const seedQuestions = require('./qaSeedData.json');

const LOW_CONFIDENCE_THRESHOLD = 0.55;
const DATA_FILE = 'qa-store.json';

let initialized = false;
let storePath = null;
let questions = [];

function normalizeText(value) {
    return String(value || '')
        .toLowerCase()
        .replace(/[^a-z0-9\s]/g, ' ')
        .replace(/\s+/g, ' ')
        .trim();
}

function tokenize(value) {
    return normalizeText(value)
        .split(' ')
        .filter(Boolean);
}

function uniqueTokens(value) {
    return new Set(tokenize(value));
}

function tokenSetScore(left, right) {
    const leftTokens = uniqueTokens(left);
    const rightTokens = uniqueTokens(right);

    if (leftTokens.size === 0 || rightTokens.size === 0) {
        return 0;
    }

    let overlap = 0;
    for (const token of leftTokens) {
        if (rightTokens.has(token)) {
            overlap++;
        }
    }

    return (2 * overlap) / (leftTokens.size + rightTokens.size);
}

function keywordScore(queryTokens, keywords, questionText) {
    if (queryTokens.size === 0) {
        return 0;
    }

    const keywordTokens = new Set();
    for (const keyword of keywords || []) {
        for (const token of tokenize(keyword)) {
            keywordTokens.add(token);
        }
    }

    for (const token of tokenize(questionText)) {
        keywordTokens.add(token);
    }

    let overlap = 0;
    for (const token of queryTokens) {
        if (keywordTokens.has(token)) {
            overlap++;
        }
    }

    return overlap / queryTokens.size;
}

function serializeQuestion(question) {
    return {
        id: question.id,
        question: question.question,
        category: question.category,
        difficulty: question.difficulty || 'medium',
        short_answer: question.short_answer,
        medium_answer: question.medium_answer,
        deep_answer: question.deep_answer,
        follow_up_questions: Array.isArray(question.follow_up_questions) ? question.follow_up_questions : [],
        keywords: Array.isArray(question.keywords) ? question.keywords : [],
        topic: question.topic || null,
        embedding_hint: question.embedding_hint || null,
        usage_count: Number(question.usage_count || 0),
        last_confidence: typeof question.last_confidence === 'number' ? question.last_confidence : null,
    };
}

function saveStore() {
    fs.mkdirSync(path.dirname(storePath), { recursive: true });
    fs.writeFileSync(storePath, JSON.stringify({ questions }, null, 2), 'utf8');
}

function ensureInitialized() {
    if (initialized) {
        return;
    }

    storePath = path.join(app.getPath('userData'), DATA_FILE);

    if (fs.existsSync(storePath)) {
        const existingStore = JSON.parse(fs.readFileSync(storePath, 'utf8'));
        questions = Array.isArray(existingStore.questions) ? existingStore.questions.map(serializeQuestion) : [];
    }

    if (questions.length === 0) {
        questions = seedQuestions.map((question, index) =>
            serializeQuestion({
                ...question,
                id: index + 1,
                usage_count: 0,
                last_confidence: null,
            })
        );
        saveStore();
    }

    initialized = true;
}

function rankQuestions(query) {
    ensureInitialized();

    const normalizedQuery = normalizeText(query);
    const queryTokens = uniqueTokens(query);

    return questions
        .map(question => {
            const normalizedQuestion = normalizeText(question.question);
            const exactMatch = normalizedQuery === normalizedQuestion;
            const keyword = keywordScore(queryTokens, question.keywords, question.question);
            const questionScore = tokenSetScore(normalizedQuery, normalizedQuestion);
            const answerScore = tokenSetScore(normalizedQuery, question.short_answer) * 0.7;
            const fuzzyScore = Math.max(questionScore, answerScore);
            const confidence = Math.max(exactMatch ? 1 : 0, Math.min(0.98, keyword * 0.55 + fuzzyScore * 0.45));

            return {
                question,
                exactMatch,
                confidence: Number(confidence.toFixed(4)),
            };
        })
        .sort((left, right) => {
            if (left.exactMatch !== right.exactMatch) {
                return left.exactMatch ? -1 : 1;
            }
            if (left.confidence !== right.confidence) {
                return right.confidence - left.confidence;
            }
            return right.question.usage_count - left.question.usage_count;
        });
}

function askQuestion(query) {
    const trimmedQuery = String(query || '').trim();
    if (trimmedQuery.length < 2) {
        throw new Error('Question must contain at least 2 characters');
    }

    const ranked = rankQuestions(trimmedQuery);
    if (ranked.length === 0) {
        throw new Error('No questions available');
    }

    const best = ranked[0];
    best.question.usage_count += 1;
    best.question.last_confidence = best.confidence;
    saveStore();

    const suggestions =
        best.confidence < LOW_CONFIDENCE_THRESHOLD
            ? ranked.slice(0, 3).map(candidate => ({
                  id: candidate.question.id,
                  question: candidate.question.question,
                  category: candidate.question.category,
                  confidence: candidate.confidence,
              }))
            : [];

    return {
        matched_question: best.question.question,
        category: best.question.category,
        confidence: best.confidence,
        short_answer: best.question.short_answer,
        medium_answer: best.question.medium_answer,
        deep_answer: best.question.deep_answer,
        follow_up_questions: best.question.follow_up_questions,
        suggestions,
    };
}

function listQuestions() {
    ensureInitialized();
    return questions
        .slice()
        .sort((left, right) => left.category.localeCompare(right.category) || left.id - right.id)
        .map(serializeQuestion);
}

function health() {
    ensureInitialized();
    return { status: 'ok', count: questions.length };
}

function setupQaIpcHandlers() {
    ipcMain.handle('qa:health', async () => health());
    ipcMain.handle('qa:ask', async (event, payload) => askQuestion(payload && payload.query));
    ipcMain.handle('qa:list-questions', async () => listQuestions());
}

module.exports = {
    askQuestion,
    health,
    listQuestions,
    setupQaIpcHandlers,
};
