FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
# In a real project we would use a requirements.txt, but here we just install what we used.
RUN pip install --upgrade pip
RUN pip install django djangorestframework djangorestframework-simplejwt psycopg2-binary miniaudio
# Note: psycopg2 is used for Postgres

COPY . /app/

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
