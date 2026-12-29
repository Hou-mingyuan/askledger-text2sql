FROM node:24.24.0-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build && cat node_modules/vue/LICENSE node_modules/@lucide/vue/LICENSE \
    node_modules/@fontsource-variable/inter/LICENSE \
    node_modules/@fontsource-variable/jetbrains-mono/LICENSE > dist/licenses.txt

FROM python:3.13.18-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY data/ data/
RUN python -m data.seed && chmod 0444 data/askledger.db
COPY backend/ backend/
COPY LICENSE scripts/check_demo.py ./
COPY --from=ui /ui/dist/ frontend/dist/
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["python", "-m", "uvicorn", "backend.main:web_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
