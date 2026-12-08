const joi = require('joi');

exports.askSchema = joi.object({
    question: joi.string().trim().min(3).max(500).required(),
});
