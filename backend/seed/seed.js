// Seeds MongoDB with curated destinations and runs each through the same
// create pipeline as the API (validation -> AI summary -> RAG indexing).
// Usage: npm run seed            (skips destinations that already exist)
const path = require('path');
require('dotenv').config({ path: path.resolve(__dirname, '../.env') });

const mongoose = require('mongoose');
const connectDB = require('../src/config/db');
const Destination = require('../src/models/destination.model');
const { createDestination } = require('../src/services/destination.service');
const { createDestinationSchema } = require('../src/validators/destination.validator');
const destinations = require('./destinations.json');

const run = async () => {
    await connectDB();
    let created = 0;
    for (const data of destinations) {
        const { error } = createDestinationSchema.validate(data);
        if (error) {
            console.error(`Skipping ${data.name}: ${error.details[0].message}`);
            continue;
        }
        if (await Destination.exists({ name: data.name, countryCode: 'IN' })) {
            console.log(`Exists, skipping: ${data.name}`);
            continue;
        }
        process.stdout.write(`Creating ${data.name}... `);
        const destination = await createDestination(data);
        console.log(destination.aiSummary ? 'done (with AI summary)' : 'done (no AI summary)');
        created += 1;
    }
    console.log(`Seeded ${created} new destinations.`);
    await mongoose.disconnect();
};

run().catch((err) => {
    console.error(err);
    process.exit(1);
});
