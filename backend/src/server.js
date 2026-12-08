const path = require('path');
require('dotenv').config({ path: path.resolve(__dirname, '../.env') });

const app = require('./app');
const connectDB = require('./config/db');
const { reindexAllDestinations } = require('./services/destination.service');

const PORT = process.env.PORT || 5000;

// The AI service may still be loading its embedding model, so retry a few times.
const syncVectorIndex = async (attempt = 1) => {
    const { total, indexed, failed } = await reindexAllDestinations();
    if (failed.length && attempt < 5) {
        console.warn(`RAG sync: ${indexed}/${total} indexed, retrying in 5s (attempt ${attempt})`);
        setTimeout(() => syncVectorIndex(attempt + 1), 5000);
        return;
    }
    console.log(`RAG sync: ${indexed}/${total} destinations indexed`);
};

const start = async () => {
    await connectDB();
    app.listen(PORT, () => console.log(`Backend running on port ${PORT}`));
    if (process.env.REINDEX_ON_START !== 'false') {
        syncVectorIndex().catch((err) => console.error('RAG sync failed:', err.message));
    }
};

start();
