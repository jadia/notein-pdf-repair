# ==============================================================================
# Stage 1: Build & dependency installation using uv
# ==============================================================================
FROM python:3.12-slim AS builder

# Install uv from the official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Set the working directory
WORKDIR /app

# Optimize python behavior and enable bytecode compilation
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

# Copy dependency definition files
COPY pyproject.toml uv.lock ./

# Install dependencies into a virtual environment at /app/.venv
# Use cache mount to speed up uv package installations
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

# ==============================================================================
# Stage 2: Clean, minimal runtime image
# ==============================================================================
FROM python:3.12-slim AS runner

WORKDIR /app

# Copy the pre-built virtual environment from builder stage
COPY --from=builder /app/.venv /app/.venv

# Copy only the necessary python source files and Streamlit configuration
COPY app.py fix_pdf_annotations.py sync_pdf_navigation.py ./
COPY .streamlit/config.toml ./.streamlit/config.toml

# Set environment variables
# - Prepend our virtual environment's bin to PATH so streamlit and python are run from it
# - Disable python buffering for real-time container log access
# - Force Streamlit to bind to 0.0.0.0 and headless mode for production readiness
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Expose Streamlit port
EXPOSE 8501

# Streamlit Healthcheck using Python's standard library to keep the image slim (no curl/wget needed)
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"]

# Run Streamlit
ENTRYPOINT ["streamlit", "run", "app.py"]
