FROM node:20-alpine

ENV NODE_ENV=production
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY src ./src
COPY seed ./seed

USER node
EXPOSE 9090
CMD ["node", "src/server.js"]
