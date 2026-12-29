FROM node:22-slim AS web
WORKDIR /web
COPY frontend/ .
RUN rm -rf node_modules && npm install && VITE_API_URL= npm run build

FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY --from=web /web/dist frontend/dist
RUN rm -rf backend/uploads backend/data/users.db && mkdir -p backend/uploads
CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
