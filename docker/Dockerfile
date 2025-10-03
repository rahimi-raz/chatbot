# Base Image
FROM artifact.efarda.ir/ai/python:3.12.4-chatbot
# artifact.efarda.ir/ai/python:3.12.4-chatbot-slim

# Set Environment Variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Set workdir
WORKDIR /chatbot
COPY . .

# # Copy requirements
COPY ./docker/requirements.txt .

# # Local registry, upgrading pip and install requirements
RUN --mount=type=cache,target=/root/.cache \
      pip install -r requirements.txt


# Expose 5000 port of gunicorn
EXPOSE 5000

# Run project
CMD ["gunicorn", "-w", "5", "-b", "0.0.0.0:5000", "runserver:app", "--timeout", "100", "--preload", "--access-logfile", "logs/guc-access.log", "--error-logfile", "logs/guc-error.log"]

