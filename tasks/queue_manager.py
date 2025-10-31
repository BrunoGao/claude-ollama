"""
Claude + Ollama Fusion System - Enterprise Task Queue Manager
Redis/Celery-based distributed task processing for high-volume workloads
"""

import os
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import redis
from celery import Celery
from celery.result import AsyncResult
import structlog

logger = structlog.get_logger()

# Configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL

# Initialize Celery app
celery_app = Celery(
    'claude_ollama_fusion',
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=600,  # 10 minutes
    task_soft_time_limit=540,  # 9 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    result_expires=3600,  # 1 hour
    task_annotations={'*': {'rate_limit': '10/m'}},
)

class TaskStatus(str, Enum):
    PENDING = "PENDING"
    STARTED = "STARTED"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    RETRY = "RETRY"
    REVOKED = "REVOKED"

class TaskPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

@dataclass
class TaskRequest:
    task_id: str
    prompt: str
    model: str = "qwen2.5-coder:32b"
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    priority: TaskPriority = TaskPriority.NORMAL
    tags: List[str] = None
    callback_url: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    timeout: int = 300
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.metadata is None:
            self.metadata = {}

@dataclass
class TaskResult:
    task_id: str
    status: TaskStatus
    result: Optional[str] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None
    file_path: Optional[str] = None
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    worker_id: Optional[str] = None
    retry_count: int = 0
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class RedisTaskQueue:
    """Redis-based task queue management"""

    def __init__(self, redis_url: str = REDIS_URL):
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        self.task_key_prefix = "claude_ollama:task:"
        self.queue_key_prefix = "claude_ollama:queue:"
        self.stats_key = "claude_ollama:stats"

    def enqueue_task(self, task_request: TaskRequest) -> str:
        """Enqueue a task for processing"""
        task_data = asdict(task_request)

        # Store task data
        task_key = f"{self.task_key_prefix}{task_request.task_id}"
        self.redis_client.hset(task_key, mapping=task_data)

        # Add to priority queue
        queue_key = f"{self.queue_key_prefix}{task_request.priority.value}"
        score = datetime.now().timestamp()

        # Priority scoring (urgent gets higher score)
        priority_scores = {
            TaskPriority.URGENT: 1000,
            TaskPriority.HIGH: 100,
            TaskPriority.NORMAL: 10,
            TaskPriority.LOW: 1
        }
        score += priority_scores.get(task_request.priority, 10)

        self.redis_client.zadd(queue_key, {task_request.task_id: score})

        # Update stats
        self.redis_client.hincrby(self.stats_key, "total_tasks", 1)
        self.redis_client.hincrby(self.stats_key, f"priority_{task_request.priority.value}", 1)

        logger.info("Task enqueued",
                   task_id=task_request.task_id,
                   priority=task_request.priority.value)

        return task_request.task_id

    def dequeue_task(self, priority: TaskPriority = TaskPriority.NORMAL) -> Optional[str]:
        """Dequeue next task from specified priority queue"""
        queue_key = f"{self.queue_key_prefix}{priority.value}"

        # Get next task (highest score first)
        tasks = self.redis_client.zrevrange(queue_key, 0, 0)

        if tasks:
            task_id = tasks[0]
            # Remove from queue
            self.redis_client.zrem(queue_key, task_id)

            # Update status to STARTED
            task_key = f"{self.task_key_prefix}{task_id}"
            self.redis_client.hset(task_key, "status", TaskStatus.STARTED.value)
            self.redis_client.hset(task_key, "started_at", datetime.now().isoformat())

            logger.info("Task dequeued", task_id=task_id, priority=priority.value)
            return task_id

        return None

    def get_task(self, task_id: str) -> Optional[TaskRequest]:
        """Get task details"""
        task_key = f"{self.task_key_prefix}{task_id}"
        task_data = self.redis_client.hgetall(task_key)

        if task_data:
            # Convert string fields back
            if 'created_at' in task_data:
                task_data['created_at'] = datetime.fromisoformat(task_data['created_at'])

            return TaskRequest(**task_data)

        return None

    def update_task_status(self, task_id: str, status: TaskStatus,
                          result: Optional[str] = None, error: Optional[str] = None,
                          file_path: Optional[str] = None, execution_time: Optional[float] = None) -> bool:
        """Update task status and results"""
        task_key = f"{self.task_key_prefix}{task_id}"

        if not self.redis_client.exists(task_key):
            return False

        updates = {
            "status": status.value,
            "completed_at": datetime.now().isoformat()
        }

        if result is not None:
            updates["result"] = result
        if error is not None:
            updates["error"] = error
        if file_path is not None:
            updates["file_path"] = file_path
        if execution_time is not None:
            updates["execution_time"] = str(execution_time)

        self.redis_client.hset(task_key, mapping=updates)

        # Update stats
        if status == TaskStatus.SUCCESS:
            self.redis_client.hincrby(self.stats_key, "completed_tasks", 1)
        elif status == TaskStatus.FAILURE:
            self.redis_client.hincrby(self.stats_key, "failed_tasks", 1)

        logger.info("Task status updated",
                   task_id=task_id,
                   status=status.value)

        return True

    def get_queue_stats(self) -> Dict[str, Any]:
        """Get queue statistics"""
        stats = self.redis_client.hgetall(self.stats_key)

        # Get queue lengths
        queue_lengths = {}
        for priority in TaskPriority:
            queue_key = f"{self.queue_key_prefix}{priority.value}"
            length = self.redis_client.zcard(queue_key)
            queue_lengths[f"queue_{priority.value}"] = length

        # Convert string values to integers
        for key, value in stats.items():
            try:
                stats[key] = int(value)
            except ValueError:
                pass

        stats.update(queue_lengths)
        return stats

    def get_active_tasks(self, limit: int = 100) -> List[str]:
        """Get list of active (non-completed) tasks"""
        pattern = f"{self.task_key_prefix}*"
        task_keys = self.redis_client.keys(pattern)

        active_tasks = []
        for task_key in task_keys[:limit * 2]:  # Get more than needed to filter
            status = self.redis_client.hget(task_key, "status")
            if status and status not in [TaskStatus.SUCCESS.value, TaskStatus.FAILURE.value]:
                task_id = task_key.replace(self.task_key_prefix, "")
                active_tasks.append(task_id)
                if len(active_tasks) >= limit:
                    break

        return active_tasks

    def cleanup_old_tasks(self, days: int = 7) -> int:
        """Clean up old completed tasks"""
        cutoff_date = datetime.now() - timedelta(days=days)
        cutoff_timestamp = cutoff_date.timestamp()

        pattern = f"{self.task_key_prefix}*"
        task_keys = self.redis_client.keys(pattern)

        deleted_count = 0
        for task_key in task_keys:
            completed_at_str = self.redis_client.hget(task_key, "completed_at")
            if completed_at_str:
                try:
                    completed_at = datetime.fromisoformat(completed_at_str)
                    if completed_at.timestamp() < cutoff_timestamp:
                        status = self.redis_client.hget(task_key, "status")
                        if status in [TaskStatus.SUCCESS.value, TaskStatus.FAILURE.value]:
                            self.redis_client.delete(task_key)
                            deleted_count += 1
                except ValueError:
                    continue

        logger.info("Old tasks cleaned up", deleted_count=deleted_count, days=days)
        return deleted_count

# Celery Tasks
@celery_app.task(bind=True, name='execute_llm_task')
def execute_llm_task(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
    """Execute LLM task using Celery worker"""
    try:
        # Import here to avoid circular imports
        import requests
        import time
        import os
        from datetime import datetime

        task_id = task_data['task_id']
        prompt = task_data['prompt']
        model = task_data.get('model', 'qwen2.5-coder:32b')
        temperature = task_data.get('temperature', 0.7)
        timeout = task_data.get('timeout', 300)

        logger.info("Executing Celery task",
                   task_id=task_id,
                   model=model,
                   worker_id=self.request.id)

        # Call Ollama API
        ollama_url = "http://localhost:11434/api/chat"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": temperature}
        }

        start_time = time.time()
        response = requests.post(ollama_url, json=payload, timeout=timeout)
        execution_time = time.time() - start_time

        if response.status_code == 200:
            result = response.json()
            content = result["message"]["content"]

            # Save to file if needed
            file_path = None
            if task_data.get('save_to_file', True):
                output_dir = task_data.get('output_dir', './outputs')
                os.makedirs(output_dir, exist_ok=True)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                extension = "py" if "```python" in content[:100] else "txt"
                filename = f"celery_task_{task_id}_{timestamp}.{extension}"
                file_path = os.path.join(output_dir, filename)

                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)

            return {
                "task_id": task_id,
                "status": TaskStatus.SUCCESS.value,
                "result": content,
                "execution_time": execution_time,
                "file_path": file_path,
                "worker_id": self.request.id,
                "completed_at": datetime.now().isoformat()
            }
        else:
            error_msg = f"Ollama API error: {response.status_code} - {response.text}"
            return {
                "task_id": task_id,
                "status": TaskStatus.FAILURE.value,
                "error": error_msg,
                "execution_time": execution_time,
                "worker_id": self.request.id,
                "completed_at": datetime.now().isoformat()
            }

    except Exception as e:
        logger.error("Celery task failed", task_id=task_data.get('task_id'), error=str(e))
        return {
            "task_id": task_data.get('task_id'),
            "status": TaskStatus.FAILURE.value,
            "error": str(e),
            "worker_id": self.request.id if 'self' in locals() else None,
            "completed_at": datetime.now().isoformat()
        }

class TaskQueueManager:
    """High-level task queue management interface"""

    def __init__(self):
        self.redis_queue = RedisTaskQueue()
        self.celery_app = celery_app

    def submit_task(self, task_request: TaskRequest) -> str:
        """Submit task for processing"""
        # Generate task ID if not provided
        if not task_request.task_id:
            task_request.task_id = str(uuid.uuid4())[:8] + "_" + datetime.now().strftime("%Y%m%d_%H%M%S")

        # Set creation time
        if not task_request.created_at:
            task_request.created_at = datetime.now()

        # Submit to Celery
        task_data = asdict(task_request)
        task_data['save_to_file'] = True  # Always save files in production

        celery_task = execute_llm_task.delay(task_data)

        # Store task mapping
        self.redis_queue.redis_client.set(
            f"celery_mapping:{task_request.task_id}",
            celery_task.id
        )

        logger.info("Task submitted to Celery",
                   task_id=task_request.task_id,
                   celery_id=celery_task.id)

        return task_request.task_id

    def get_task_status(self, task_id: str) -> Optional[TaskResult]:
        """Get task status and results"""
        # Get Celery task ID
        celery_id = self.redis_queue.redis_client.get(f"celery_mapping:{task_id}")

        if not celery_id:
            return None

        # Get Celery result
        result = AsyncResult(celery_id, app=self.celery_app)

        # Map Celery status to our enum
        status_mapping = {
            'PENDING': TaskStatus.PENDING,
            'STARTED': TaskStatus.STARTED,
            'SUCCESS': TaskStatus.SUCCESS,
            'FAILURE': TaskStatus.FAILURE,
            'RETRY': TaskStatus.RETRY,
            'REVOKED': TaskStatus.REVOKED
        }

        status = status_mapping.get(result.status, TaskStatus.PENDING)

        task_result = TaskResult(
            task_id=task_id,
            status=status,
            result=result.result if result.successful() else None,
            error=str(result.info) if result.failed() else None,
            metadata={
                'celery_id': celery_id,
                'celery_status': result.status
            }
        )

        # Parse result data if available
        if result.successful() and isinstance(result.result, dict):
            for key, value in result.result.items():
                if hasattr(task_result, key):
                    setattr(task_result, key, value)

        return task_result

    def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task"""
        celery_id = self.redis_queue.redis_client.get(f"celery_mapping:{task_id}")

        if celery_id:
            self.celery_app.control.revoke(celery_id, terminate=True)
            logger.info("Task cancelled", task_id=task_id, celery_id=celery_id)
            return True

        return False

    def get_queue_info(self) -> Dict[str, Any]:
        """Get comprehensive queue information"""
        # Get Redis stats
        redis_stats = self.redis_queue.get_queue_stats()

        # Get Celery worker info
        inspect = self.celery_app.control.inspect()
        active_tasks = inspect.active()
        scheduled_tasks = inspect.scheduled()

        # Combine stats
        queue_info = {
            "redis_stats": redis_stats,
            "celery_workers": len(active_tasks) if active_tasks else 0,
            "active_celery_tasks": sum(len(tasks) for tasks in (active_tasks or {}).values()),
            "scheduled_celery_tasks": sum(len(tasks) for tasks in (scheduled_tasks or {}).values()),
            "timestamp": datetime.now().isoformat()
        }

        return queue_info

# Example usage
if __name__ == "__main__":
    # Initialize queue manager
    manager = TaskQueueManager()

    # Create sample task
    task_request = TaskRequest(
        task_id="",
        prompt="Write a Python function that implements binary search",
        model="qwen2.5-coder:32b",
        priority=TaskPriority.HIGH,
        tags=["algorithm", "python", "search"],
        metadata={"project": "algorithms", "version": "1.0"}
    )

    # Submit task
    task_id = manager.submit_task(task_request)
    print(f"Task submitted: {task_id}")

    # Check status
    import time
    time.sleep(2)

    status = manager.get_task_status(task_id)
    if status:
        print(f"Task status: {status.status}")
        if status.result:
            print(f"Result length: {len(status.result)}")
        if status.error:
            print(f"Error: {status.error}")

    # Get queue info
    queue_info = manager.get_queue_info()
    print(f"Queue info: {json.dumps(queue_info, indent=2)}")