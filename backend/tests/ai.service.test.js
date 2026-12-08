const test = require('node:test');
const assert = require('node:assert');
const { buildIndexText } = require('../src/services/ai.service');
const { createDestinationSchema } = require('../src/validators/destination.validator');
const seed = require('../seed/destinations.json');

test('index text includes populated fields and skips empty ones', () => {
    const text = buildIndexText({
        name: 'Goa', region: 'Goa', terrain: 'COASTAL',
        bestMonths: ['November', 'December'], safetyTips: [], dos: ['Wear a helmet'],
        averageCostPerDay: 3000,
    });
    assert.match(text, /Best months to visit: November, December/);
    assert.match(text, /Average cost per day: INR 3000/);
    assert.match(text, /Dos: Wear a helmet/);
    assert.doesNotMatch(text, /Safety tips/);
    assert.doesNotMatch(text, /undefined/);
});

test('index text works when optional arrays are missing', () => {
    const text = buildIndexText({ name: 'Hampi', region: 'Karnataka', terrain: 'PLAINS' });
    assert.strictEqual(text, 'Destination: Hampi\nRegion: Karnataka\nTerrain: PLAINS');
});

test('validator rejects unknown terrain', () => {
    const { error } = createDestinationSchema.validate({ name: 'Atlantis', region: 'Ocean', terrain: 'UNDERWATER' });
    assert.ok(error);
});

test('every seed destination passes validation', () => {
    for (const destination of seed) {
        assert.strictEqual(createDestinationSchema.validate(destination).error, undefined, destination.name);
    }
});
