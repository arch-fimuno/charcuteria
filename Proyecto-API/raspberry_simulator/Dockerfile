FROM python:3.12-slim

# Create non-root user
RUN useradd -m -u 1000 appuser

# Set working directory
WORKDIR /home/appuser

# Install dependencies
RUN pip install --no-cache-dir paho-mqtt numpy

# Copy simulator files
COPY mqtt_simulator.py .

# Change ownership to appuser
RUN chown -R appuser:appuser /home/appuser

# Switch to non-root user
USER appuser

# Run simulator
CMD ["python", "mqtt_simulator.py"]
