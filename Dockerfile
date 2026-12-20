FROM node:22-alpine AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
ARG VITE_DEMO_MODE=true
ENV VITE_DEMO_MODE=$VITE_DEMO_MODE
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r ./backend/requirements.txt
COPY backend/app ./backend/app
COPY scripts/seed_demo.py ./scripts/seed_demo.py
COPY --from=frontend-build /build/dist ./frontend/dist
RUN mkdir -p ./backend/data/cv_files && chmod -R 777 ./backend/data
WORKDIR /app/backend
EXPOSE 8000 7860
CMD ["sh", "-c", "if [ \"$DEMO_MODE\" = \"true\" ]; then python /app/scripts/seed_demo.py; fi && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
