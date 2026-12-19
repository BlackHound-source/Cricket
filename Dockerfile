FROM node:20-bookworm-slim AS frontend-build
WORKDIR /frontend
COPY mathsproach-3d/package*.json ./
RUN npm install --no-audit --no-fund
COPY mathsproach-3d/ ./
COPY photos/ /photos/
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 IPL_DATA_DIR=/var/data/ipl
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt
COPY backend/ /app/backend/
COPY data/archive/ /app/data/archive/
COPY --from=frontend-build /frontend/dist /app/mathsproach-3d/dist
EXPOSE 8000
CMD ["sh", "-c", "cd /app/backend && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
