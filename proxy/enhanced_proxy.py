"""
Claude + Ollama Fusion System - Enhanced Proxy
Advanced proxy with task management, file output, and result tracking
"""

from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
import requests
import json
import time
import os
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
import structlog
import aiofiles
from enum import Enum

# Configure structured logging
logger = structlog.get_logger()

app = FastAPI(
    title="Claude-Ollama Enhanced Fusion Proxy",
    description="Advanced task management and file output for Claude-Ollama integration",
    version="2.0.0"
)

# Configuration
OLLAMA_API = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "qwen2.5-coder:32b"
TIMEOUT = 300
OUTPUT_DIR = "./outputs"
LOGS_DIR = "./logs"

# Ensure directories exist
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

class TaskPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class ExecuteRequest(BaseModel):
    prompt: str
    model: Optional[str] = DEFAULT_MODEL
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None
    save_to_file: Optional[bool] = True
    task_name: Optional[str] = None
    priority: Optional[TaskPriority] = TaskPriority.NORMAL
    tags: Optional[List[str]] = []

class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    model: str
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    execution_time: Optional[float] = None
    file_path: Optional[str] = None
    response: Optional[str] = None
    error: Optional[str] = None
    prompt_length: int
    response_length: Optional[int] = None
    tags: List[str]

# Task storage (in production, use Redis or database)
task_storage: Dict[str, TaskResponse] = {}

def generate_task_id() -> str:
    """Generate unique task ID"""
    return str(uuid.uuid4())[:8] + "_" + datetime.now().strftime("%Y%m%d_%H%M%S")

def get_file_path(task_id: str, extension: str = "txt") -> str:
    """Generate file path for task output"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"task_{task_id}_{timestamp}.{extension}"
    return os.path.join(OUTPUT_DIR, filename)

async def save_task_to_file(task_id: str, content: str, extension: str = "txt") -> str:
    """Save task content to file"""
    file_path = get_file_path(task_id, extension)
    async with aiofiles.open(file_path, 'w', encoding='utf-8') as f:
        await f.write(content)
    logger.info("Task saved to file", task_id=task_id, file_path=file_path)
    return file_path

async def save_task_metadata(task: TaskResponse):
    """Save task metadata to JSON log"""
    log_file = os.path.join(LOGS_DIR, f"tasks_{datetime.now().strftime('%Y%m%d')}.json")

    # Read existing tasks
    tasks = []
    if os.path.exists(log_file):
        async with aiofiles.open(log_file, 'r') as f:
            try:
                content = await f.read()
                if content.strip():
                    tasks = json.loads(content)
            except json.JSONDecodeError:
                tasks = []

    # Add new task
    tasks.append(task.dict())

    # Save back
    async with aiofiles.open(log_file, 'w') as f:
        await f.write(json.dumps(tasks, indent=2, default=str))

async def execute_task_background(task_id: str, request: ExecuteRequest):
    """Execute task in background"""
    task = task_storage[task_id]

    try:
        # Update status to running
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()
        await save_task_metadata(task)

        # Prepare Ollama payload
        payload = {
            "model": request.model,
            "messages": [{"role": "user", "content": request.prompt}],
            "stream": False
        }

        if request.temperature:
            payload["options"] = payload.get("options", {})
            payload["options"]["temperature"] = request.temperature

        logger.info("Executing task", task_id=task_id, model=request.model)

        start_time = time.time()
        response = requests.post(OLLAMA_API, json=payload, timeout=TIMEOUT)
        execution_time = time.time() - start_time

        if response.status_code == 200:
            result = response.json()
            content = result["message"]["content"]

            # Save to file if requested
            file_path = None
            if request.save_to_file:
                # Determine file extension based on content
                extension = "py" if "```python" in content[:100] else "txt"
                file_path = await save_task_to_file(task_id, content, extension)

            # Update task
            task.status = TaskStatus.COMPLETED
            task.response = content
            task.response_length = len(content)
            task.execution_time = execution_time
            task.file_path = file_path
            task.completed_at = datetime.now()

            logger.info("Task completed successfully",
                       task_id=task_id,
                       execution_time=execution_time,
                       file_path=file_path)
        else:
            raise Exception(f"Ollama API error: {response.status_code} - {response.text}")

    except Exception as e:
        task.status = TaskStatus.FAILED
        task.error = str(e)
        task.completed_at = datetime.now()
        logger.error("Task failed", task_id=task_id, error=str(e))

    finally:
        await save_task_metadata(task)

@app.get("/")
async def root():
    """Health check"""
    return {
        "status": "healthy",
        "service": "Claude-Ollama Enhanced Fusion Proxy",
        "version": "2.0.0",
        "active_tasks": len([t for t in task_storage.values() if t.status == TaskStatus.RUNNING])
    }

@app.post("/execute", response_model=TaskResponse)
async def create_task(request: ExecuteRequest, background_tasks: BackgroundTasks):
    """Create and execute a new task"""

    # Validate prompt
    if not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")

    # Generate task ID
    task_id = generate_task_id()
    if not request.task_name:
        request.task_name = f"Task {task_id}"

    # Create task
    task = TaskResponse(
        task_id=task_id,
        status=TaskStatus.PENDING,
        model=request.model,
        created_at=datetime.now(),
        prompt_length=len(request.prompt),
        tags=request.tags or []
    )

    # Store task
    task_storage[task_id] = task

    # Execute in background
    background_tasks.add_task(execute_task_background, task_id, request)

    logger.info("Task created", task_id=task_id, model=request.model)
    return task

@app.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    """Get task status and details"""
    if task_id not in task_storage:
        raise HTTPException(status_code=404, detail="Task not found")
    return task_storage[task_id]

@app.get("/tasks", response_model=List[TaskResponse])
async def list_tasks(
    status: Optional[TaskStatus] = None,
    limit: Optional[int] = 50,
    offset: Optional[int] = 0
):
    """List tasks with optional filtering"""
    tasks = list(task_storage.values())

    # Filter by status
    if status:
        tasks = [t for t in tasks if t.status == status]

    # Sort by creation time (newest first)
    tasks.sort(key=lambda x: x.created_at, reverse=True)

    # Apply pagination
    return tasks[offset:offset + limit]

@app.get("/tasks/{task_id}/file")
async def get_task_file(task_id: str):
    """Download task output file"""
    if task_id not in task_storage:
        raise HTTPException(status_code=404, detail="Task not found")

    task = task_storage[task_id]
    if not task.file_path or not os.path.exists(task.file_path):
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path=task.file_path,
        filename=os.path.basename(task.file_path),
        media_type='text/plain'
    )

@app.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """Delete task and associated files"""
    if task_id not in task_storage:
        raise HTTPException(status_code=404, detail="Task not found")

    task = task_storage[task_id]

    # Delete output file if exists
    if task.file_path and os.path.exists(task.file_path):
        os.remove(task.file_path)

    # Remove from storage
    del task_storage[task_id]

    logger.info("Task deleted", task_id=task_id)
    return {"message": "Task deleted successfully"}

@app.get("/stats")
async def get_stats():
    """Get system statistics"""
    tasks = list(task_storage.values())

    stats = {
        "total_tasks": len(tasks),
        "by_status": {},
        "by_model": {},
        "avg_execution_time": 0,
        "total_execution_time": 0,
        "completed_tasks": 0,
        "failed_tasks": 0
    }

    for task in tasks:
        # Count by status
        status = task.status.value
        stats["by_status"][status] = stats["by_status"].get(status, 0) + 1

        # Count by model
        model = task.model
        stats["by_model"][model] = stats["by_model"].get(model, 0) + 1

        # Execution time stats
        if task.execution_time:
            stats["total_execution_time"] += task.execution_time
            stats["completed_tasks"] += 1
        elif task.status == TaskStatus.FAILED:
            stats["failed_tasks"] += 1

    # Calculate average
    if stats["completed_tasks"] > 0:
        stats["avg_execution_time"] = stats["total_execution_time"] / stats["completed_tasks"]

    return stats

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Claude-Ollama Enhanced Fusion Proxy", port=8801)
    uvicorn.run(app, host="0.0.0.0", port=8801)