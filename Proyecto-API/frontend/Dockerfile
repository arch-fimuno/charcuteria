# syntax=docker/dockerfile:1
FROM python:3.12-slim

# Create non-root user
RUN useradd -m -u 1000 appuser

# Set working directory
WORKDIR /home/appuser/frontend

# Copy frontend files
COPY --chown=appuser:appuser app .

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Run HTTP server
CMD ["python3", "-m", "http.server", "8000"]