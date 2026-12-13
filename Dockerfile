FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends libseccomp2 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY samples ./samples
COPY eval ./eval
COPY docker/start.sh /usr/local/bin/procparity-start
RUN chmod 755 /usr/local/bin/procparity-start \
    && useradd --system --create-home procparity && mkdir -p /app/var && chown procparity /app/var
EXPOSE 8501
# Starts as root only to take ownership of a mounted volume, then drops to the procparity user.
CMD ["procparity-start"]
