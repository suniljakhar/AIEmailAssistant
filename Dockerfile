FROM python:3.11-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
RUN mkdir -p src/infrastructure/persistence data/tone_samples/custom && \
    [ -f src/infrastructure/persistence/user_profiles.json ] || \
      echo '{}' > src/infrastructure/persistence/user_profiles.json
ENV RUNNING_IN_DOCKER=true
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s \
  CMD python -c \
    "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" \
  || exit 1
CMD ["uv", "run", "streamlit", "run", "src/interface/ui/app.py", \
     "--server.port=8501", "--server.address=0.0.0.0", \
     "--server.headless=true", "--server.fileWatcherType=none"]
