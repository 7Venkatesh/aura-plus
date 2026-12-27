FROM node:24-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production PORT=10000
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY codepart/ ./codepart/
COPY --from=frontend /app/frontend/dist ./frontend/dist
RUN useradd --system --create-home --uid 10001 aura && chown -R aura:aura /app
USER aura
EXPOSE 10000
CMD ["sh","-c","exec python -m uvicorn main:app --app-dir codepart --host 0.0.0.0 --port $PORT --no-proxy-headers --no-access-log"]
