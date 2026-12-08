const axios = require('axios');

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || 'http://localhost:8000';

// LLM calls on a laptop can be slow, but a request must never hang forever.
const ai = axios.create({
    baseURL: `${AI_SERVICE_URL}/api`,
    timeout: Number(process.env.AI_TIMEOUT_MS) || 120000,
});

const list = (value) => (Array.isArray(value) ? value.join(', ') : '');

// Builds the text that gets embedded for retrieval. Only fields with data are included,
// so the LLM never sees empty "Safety tips:" lines it might try to fill in.
const buildIndexText = (destination) => {
    const lines = [
        `Destination: ${destination.name}`,
        `Region: ${destination.region}`,
        `Terrain: ${destination.terrain}`,
        destination.bestMonths?.length && `Best months to visit: ${list(destination.bestMonths)}`,
        destination.activities?.length && `Activities: ${list(destination.activities)}`,
        destination.averageCostPerDay != null && `Average cost per day: INR ${destination.averageCostPerDay}`,
        destination.safetyTips?.length && `Safety tips: ${list(destination.safetyTips)}`,
        destination.dos?.length && `Dos: ${list(destination.dos)}`,
        destination.donts?.length && `Donts: ${list(destination.donts)}`,
        destination.bookingGuide?.length && `Booking guide: ${list(destination.bookingGuide)}`,
    ];
    return lines.filter(Boolean).join('\n');
};

const generateDestinationSummary = async (destination) => {
    const { data } = await ai.post('/generate-summary', {
        name: destination.name,
        region: destination.region,
        terrain: destination.terrain,
        bestMonths: destination.bestMonths || [],
        dos: destination.dos || [],
        donts: destination.donts || [],
    });
    return data.summary;
};

const indexDestination = async (destination) => {
    await ai.post('/index-destination', {
        id: destination._id.toString(),
        text: buildIndexText(destination),
        metadata: {
            name: destination.name,
            region: destination.region,
            terrain: destination.terrain,
        },
    });
};

const askQuestion = async (question) => {
    const { data } = await ai.post('/ask', { question });
    return data;
};

module.exports = {
    buildIndexText,
    generateDestinationSummary,
    indexDestination,
    askQuestion,
};
