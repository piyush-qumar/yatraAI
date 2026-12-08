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
