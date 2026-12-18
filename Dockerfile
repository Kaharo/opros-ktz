# 1. собираем React-приложение
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src src
RUN npm run build

# 2. в рабочем образе только Python и готовые файлы
FROM python:3.12-slim
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/*.py backend/survey.json backend/cars.json backend/
COPY --from=web /web/dist frontend/dist
RUN mkdir -p backend/data && chown 1000:1000 backend/data
USER 1000
ENV HOST=0.0.0.0 PORT=8080 DB_PATH=/srv/backend/data/opros.db PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "backend/server.py"]
