"""
Dockerfile for Jupyter Notebook
Model development and analysis environment
"""
FROM jupyter/pyspark-notebook:latest

# Set working directory
WORKDIR /home/jovyan/work

# Copy requirements file
COPY docker/jupyter/requirements.txt /home/jovyan/work/requirements.txt

# Install additional Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . /home/jovyan/work/

# Create necessary directories
RUN mkdir -p /home/jovyan/work/models /home/jovyan/work/logs

# Configure Jupyter
ENV JUPYTER_ENABLE_LAB=yes
ENV JUPYTER_TOKEN=dev-token
ENV JUPYTER_PASSWORD_HASH=sha256:dev-hash

# Expose port
EXPOSE 8888

# Run Jupyter Lab
CMD ["jupyter", "lab", "--ip=0.0.0.0", "--port=8888", "--no-browser", "--allow-root", "--NotebookApp.token=''"]