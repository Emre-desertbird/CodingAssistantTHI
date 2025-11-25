#FROM python:3.11-slim
#WORKDIR /app
#COPY . /app
#RUN pip install flask
#EXPOSE 3000
#CMD ["python", "app.py"]

# Use official Python image as base
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory inside container
WORKDIR /app

# Copy requirements first to leverage Docker cache
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Expose port 3000
EXPOSE 3000

# Set the default command to run your Flask app
CMD ["python", "app.py"]
