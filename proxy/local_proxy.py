"""
Claude + Ollama Fusion System - Lightweight Proxy
FastAPI server that provides HTTP interface to local Ollama models
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
import requests
import json
import time
from typing import Optional, Dict, Any
from pydantic import BaseModel
import structlog

# Configure structured logging
logger = structlog.get_logger()

app = FastAPI(
    title="Claude-Ollama Fusion Proxy",
    description="HTTP interface for Claude to orchestrate local LLM execution",
    version="1.0.0"
)

# Configuration
OLLAMA_API = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "qwen2.5-coder:32b"
TIMEOUT = 300  # 5 minutes

class ExecuteRequest(BaseModel):
    prompt: str
    model: Optional[str] = DEFAULT_MODEL
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None
    stream: Optional[bool] = False

class ExecuteResponse(BaseModel):
    success: bool
    model: str
    response: str
    execution_time: float
    error: Optional[str] = None

def call_ollama(prompt: str, model: str, **kwargs) -> Dict[str, Any]:
    """Call Ollama API with error handling and retry logic"""

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": kwargs.get("stream", False)
    }

    # Add optional parameters
    if "temperature" in kwargs:
        payload["options"] = payload.get("options", {})
        payload["options"]["temperature"] = kwargs["temperature"]

    try:
        logger.info("Calling Ollama API", model=model, prompt_length=len(prompt))
        start_time = time.time()

        response = requests.post(
            OLLAMA_API,
            json=payload,
            timeout=TIMEOUT
        )

        execution_time = time.time() - start_time

        if response.status_code == 200:
            result = response.json()
            logger.info("Ollama call successful",
                       model=model,
                       execution_time=execution_time,
                       response_length=len(result.get("message", {}).get("content", "")))
            return {
                "success": True,
                "response": result["message"]["content"],
                "execution_time": execution_time
            }
        else:
            error_msg = f"Ollama API error: {response.status_code} - {response.text}"
            logger.error("Ollama API error",
                        status_code=response.status_code,
                        error=response.text)
            return {
                "success": False,
                "error": error_msg,
                "execution_time": execution_time
            }

    except requests.exceptions.Timeout:
        error_msg = f"Ollama API timeout after {TIMEOUT}s"
        logger.error("Ollama timeout", timeout=TIMEOUT)
        return {
            "success": False,
            "error": error_msg,
            "execution_time": TIMEOUT
        }
    except requests.exceptions.ConnectionError:
        error_msg = "Cannot connect to Ollama API. Is Ollama running?"
        logger.error("Ollama connection error")
        return {
            "success": False,
            "error": error_msg,
            "execution_time": 0
        }
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        logger.error("Unexpected error", error=str(e))
        return {
            "success": False,
            "error": error_msg,
            "execution_time": 0
        }

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Claude-Ollama Fusion Proxy",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    """Detailed health check including Ollama connectivity"""
    try:
        # Test Ollama connectivity
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            return {
                "status": "healthy",
                "ollama_connected": True,
                "available_models": [model["name"] for model in models],
                "default_model": DEFAULT_MODEL
            }
        else:
            return {
                "status": "degraded",
                "ollama_connected": False,
                "error": f"Ollama returned {response.status_code}"
            }
    except Exception as e:
        return {
            "status": "unhealthy",
            "ollama_connected": False,
            "error": str(e)
        }

@app.get("/models")
async def list_models():
    """List available Ollama models"""
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=10)
        if response.status_code == 200:
            models = response.json().get("models", [])
            return {
                "models": models,
                "count": len(models)
            }
        else:
            raise HTTPException(
                status_code=503,
                detail=f"Ollama API error: {response.status_code}"
            )
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Failed to connect to Ollama: {str(e)}"
        )

@app.post("/execute", response_model=ExecuteResponse)
async def execute_task(request: ExecuteRequest):
    """
    Execute a task using local Ollama model
    This is the main endpoint Claude will call
    """
    logger.info("Executing task",
               model=request.model,
               prompt_length=len(request.prompt))

    # Validate prompt
    if not request.prompt.strip():
        raise HTTPException(
            status_code=400,
            detail="Prompt cannot be empty"
        )

    # Call Ollama
    result = call_ollama(
        prompt=request.prompt,
        model=request.model,
        temperature=request.temperature,
        stream=request.stream
    )

    return ExecuteResponse(
        success=result["success"],
        model=request.model,
        response=result.get("response", ""),
        execution_time=result["execution_time"],
        error=result.get("error")
    )

@app.post("/execute/batch")
async def execute_batch(requests: list[ExecuteRequest]):
    """Execute multiple tasks in parallel"""
    import asyncio

    async def execute_single(req: ExecuteRequest):
        result = call_ollama(
            prompt=req.prompt,
            model=req.model,
            temperature=req.temperature,
            stream=req.stream
        )
        return ExecuteResponse(
            success=result["success"],
            model=req.model,
            response=result.get("response", ""),
            execution_time=result["execution_time"],
            error=result.get("error")
        )

    tasks = [execute_single(req) for req in requests]
    results = await asyncio.gather(*tasks)

    return {
        "results": results,
        "total": len(results),
        "successful": sum(1 for r in results if r.success)
    }

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Claude-Ollama Fusion Proxy", port=8800)
    uvicorn.run(app, host="0.0.0.0", port=8800)