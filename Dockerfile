# One image that runs the game. Any host that takes a Dockerfile can run this:
#
#   docker build -t conker .
#   docker run -p 8000:8000 conker
#
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# Dependencies change far less often than the code, so they are installed
# first: a change to a .py file then reuses this layer instead of rebuilding it.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# Nothing here needs root.
RUN useradd --create-home player
USER player

EXPOSE 8000
CMD ["sh", "-c", "uvicorn conker.web.api:app --host 0.0.0.0 --port ${PORT}"]
