const { askQuestion } = require('../services/ai.service');
const { reindexAllDestinations } = require('../services/destination.service');
const { askSchema } = require('../validators/ai.validator');

exports.ask = async (req, res) => {
    const { error, value } = askSchema.validate(req.body);
    if (error) {
        return res.status(400).json({ error: error.details[0].message });
    }
    try {
        const result = await askQuestion(value.question);
        res.status(200).json(result);
    } catch (err) {
        console.error('AI ask failed:', err.message);
        res.status(502).json({ error: 'AI service unavailable' });
    }
};

exports.reindex = async (req, res) => {
    try {
        const result = await reindexAllDestinations();
        res.status(200).json(result);
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
};
