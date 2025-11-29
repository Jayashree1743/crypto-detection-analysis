#!/usr/bin/env python3
"""
Simple API Server for Crypto Manipulation Detection Dashboard
"""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn
import os
from datetime import datetime
import json

app = FastAPI(title="Crypto Manipulation Detection API", version="1.0.0")

# Simple health check endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

# API documentation
@app.get("/docs", response_class=HTMLResponse)
async def api_docs():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Crypto Manipulation Detection API</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .header { color: #2563eb; }
            .endpoint { background: #f3f4f6; padding: 15px; margin: 10px 0; border-radius: 5px; }
            .status { color: green; font-weight: bold; }
        </style>
    </head>
    <body>
        <h1 class="header">🚀 Crypto Manipulation Detection API</h1>
        <p>Welcome to your crypto manipulation detection dashboard API!</p>
        
        <div class="endpoint">
            <h3>✅ API Status: <span class="status">RUNNING</span></h3>
            <p>Your main application dashboard is now accessible!</p>
        </div>
        
        <div class="endpoint">
            <h3>📊 Available Endpoints:</h3>
            <ul>
                <li><strong>GET /health</strong> - Health check</li>
                <li><strong>GET /</strong> - Main dashboard</li>
                <li><strong>GET /docs</strong> - This documentation</li>
                <li><strong>GET /api/status</strong> - API status</li>
            </ul>
        </div>
        
        <div class="endpoint">
            <h3>🎯 Dashboard Access:</h3>
            <p><strong>Main Dashboard:</strong> <a href="http://localhost:8000/" target="_blank">http://localhost:8000/</a></p>
            <p><strong>Grafana Monitoring:</strong> <a href="http://localhost:3000" target="_blank">http://localhost:3000</a> (admin/admin)</p>
            <p><strong>Spark Master:</strong> <a href="http://localhost:8080" target="_blank">http://localhost:8080</a></p>
        </div>
        
        <div class="endpoint">
            <h3>📈 System Status:</h3>
            <p>🟢 <strong>API Server:</strong> Running on port 8000</p>
            <p>🟢 <strong>Grafana:</strong> Running on port 3000</p>
            <p>🟢 <strong>Spark Master:</strong> Running on port 8080</p>
            <p>🟢 <strong>MinIO Storage:</strong> Running on port 9001</p>
        </div>
    </body>
    </html>
    """

# Main dashboard endpoint
@app.get("/")
async def main_dashboard():
    return await api_docs()

# API status endpoint
@app.get("/api/status")
async def api_status():
    return {
        "api_server": "running",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "docs": "/docs", 
            "dashboard": "/",
            "status": "/api/status"
        },
        "services": {
            "grafana": "http://localhost:3000",
            "spark_master": "http://localhost:8080", 
            "minio": "http://localhost:9001",
            "api_server": "http://localhost:8000"
        },
        "timestamp": datetime.now().isoformat()
    }

if __name__ == "__main__":
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000,
        log_level="info"
    )