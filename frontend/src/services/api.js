import axios from 'axios';

// All traffic goes through the backend; the browser never talks to the AI service directly.
const api = axios.create({
    baseURL: import.meta.env.VITE_API_URL || 'http://localhost:9090/api',
});

export const fetchDestinations = async (params = {}) => {
    const { data } = await api.get('/destinations', { params });
    return data;
};

export const askAssistant = async (question) => {
    const { data } = await api.post('/ai/ask', { question });
    return data;
};

// Answer feedback goes to a separate endpoint (API Gateway + Lambda in the AWS test deployment).
// Unset locally, so the buttons stay hidden.
export const FEEDBACK_URL = import.meta.env.VITE_FEEDBACK_URL || '';

export const sendFeedback = async ({ question, answer, sources, vote }) => {
    await axios.post(FEEDBACK_URL, { question, answer, sources: sources || [], vote });
};
