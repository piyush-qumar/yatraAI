const express = require('express');
const { ask, reindex } = require('../controllers/ai.controller');

const router = express.Router();

router.post('/ask', ask);
router.post('/reindex', reindex);

module.exports = router;
