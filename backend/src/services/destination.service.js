const Destination = require('../models/destination.model');
const { generateDestinationSummary, indexDestination } = require('./ai.service');

const createDestination = async (data) => {
    const destination = await Destination.create(data);

    // AI enrichment is best-effort: the destination is saved even if the AI service is down.
    try {
        destination.aiSummary = await generateDestinationSummary(destination);
        await destination.save();
    } catch (error) {
        console.error('AI summary generation failed:', error.message);
    }

    try {
        await indexDestination(destination);
    } catch (error) {
        console.error('RAG indexing failed:', error.message);
    }

    return destination;
};

const getAllDestinations = async (filters, page = 1, limit = 10) => {
    const skip = (page - 1) * limit;
    const [data, total] = await Promise.all([
        Destination.find(filters).sort({ name: 1 }).skip(skip).limit(limit),
        Destination.countDocuments(filters),
    ]);
    return { data, total, page, limit, totalPages: Math.max(1, Math.ceil(total / limit)) };
};

const getDestinationById = async (id) => Destination.findById(id);

// Re-embeds every destination in MongoDB. The AI service upserts, so this is safe to repeat.
// MongoDB is the source of truth; the vector index can always be rebuilt from it.
const reindexAllDestinations = async () => {
    const destinations = await Destination.find();
    let indexed = 0;
    const failed = [];
    for (const destination of destinations) {
        try {
            await indexDestination(destination);
            indexed += 1;
        } catch (error) {
            failed.push({ name: destination.name, error: error.message });
        }
    }
    return { total: destinations.length, indexed, failed };
};

module.exports = {
    createDestination,
    getAllDestinations,
    getDestinationById,
    reindexAllDestinations,
};
