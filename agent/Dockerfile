# Playwright's own image ships Chromium and its system libraries.
FROM mcr.microsoft.com/playwright/python:v1.49.1-noble
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY offerbound_agent ./offerbound_agent
# Run as the image's unprivileged user.
USER pwuser
ENTRYPOINT ["python", "-m", "offerbound_agent.main"]
