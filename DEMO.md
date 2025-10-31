# Claude + Ollama Fusion System - Demo Guide

## Quick Demo Setup

This guide demonstrates the complete Claude + Ollama fusion system in action.

### Prerequisites

1. **Ollama Installation**:
   ```bash
   # Install Ollama
   curl -fsSL https://ollama.ai/install.sh | sh

   # Pull a model (Qwen 2.5 Coder recommended)
   ollama pull qwen2.5-coder:32b

   # Start Ollama
   ollama serve
   ```

2. **Redis Installation** (for enterprise features):
   ```bash
   # macOS
   brew install redis

   # Start Redis
   redis-server

   # Or use Docker
   docker run -d -p 6379:6379 redis:7-alpine
   ```

3. **Python Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Demo 1: Lightweight Proxy (Basic)

Start the basic proxy server:
```bash
python proxy/local_proxy.py
```

Claude can now execute tasks:

```python
import requests

# Claude calls local LLM
response = requests.post("http://localhost:8800/execute", json={
    "prompt": "Write a Python function that implements binary search with type hints and documentation",
    "model": "qwen2.5-coder:32b",
    "temperature": 0.1
})

result = response.json()
print(f"Success: {result['success']}")
print(f"Model: {result['model']}")
print(f"Execution time: {result['execution_time']:.2f}s")
print(f"Response:\n{result['response']}")
```

## Demo 2: Enhanced Proxy (Advanced)

Start the enhanced proxy with task management:
```bash
python proxy/enhanced_proxy.py
```

Create a task with file output:
```python
import requests
import time

# Create task
response = requests.post("http://localhost:8801/execute", json={
    "prompt": "Create a complete Python web API using FastAPI for managing a todo list. Include CRUD operations, error handling, and OpenAPI documentation.",
    "model": "qwen2.5-coder:32b",
    "temperature": 0.2,
    "save_to_file": True,
    "task_name": "todo-api",
    "priority": "high",
    "tags": ["api", "fastapi", "crud"]
})

task = response.json()
task_id = task["task_id"]
print(f"Task created: {task_id}")

# Monitor task progress
while True:
    status_response = requests.get(f"http://localhost:8801/tasks/{task_id}")
    status = status_response.json()
    print(f"Status: {status['status']}")

    if status["status"] in ["completed", "failed"]:
        break

    time.sleep(2)

# Get result
if status["status"] == "completed":
    print(f"Execution time: {status['execution_time']:.2f}s")
    print(f"Output saved to: {status['file_path']}")
    print(f"Response length: {len(status['response'])} characters")
else:
    print(f"Task failed: {status['error']}")
```

## Demo 3: Claude Review System

Demonstrate automated code review:
```python
from reviewer.review_agent import CodeReviewer, ClaudeReviewInterface

# Sample generated code
code = '''
def calculate_factorial(n):
    if n < 0:
        return None
    if n == 0:
        return 1
    return n * calculate_factorial(n - 1)

def main():
    print(calculate_factorial(5))
'''

# Automated review
reviewer = CodeReviewer()
report = reviewer.review_code("demo_task", code, "python")

print(f"Review Result: {report.review_result}")
print(f"Quality Score: {report.score}")
print(f"Issues Found: {len(report.issues)}")
print(f"Strengths: {report.strengths}")

# Generate Claude review prompt
claude_interface = ClaudeReviewInterface()
prompt = claude_interface.generate_review_prompt(code, "algorithm")
print(f"\nClaude Review Prompt:\n{prompt}")
```

## Demo 4: Enterprise Queue System

Start Redis and Celery workers:
```bash
# Terminal 1: Start Redis
redis-server

# Terminal 2: Start Celery worker
celery -A tasks.queue_manager worker --loglevel=info

# Terminal 3: Start monitoring
python monitoring/system_monitor.py
```

Submit tasks to the queue:
```python
from tasks.queue_manager import TaskQueueManager, TaskRequest, TaskPriority
import time

# Initialize queue manager
manager = TaskQueueManager()

# Create multiple tasks
tasks = [
    TaskRequest(
        task_id="",
        prompt="Write a machine learning model for sentiment analysis using scikit-learn",
        model="qwen2.5-coder:32b",
        priority=TaskPriority.HIGH,
        tags=["ml", "nlp", "sklearn"]
    ),
    TaskRequest(
        task_id="",
        prompt="Create a data visualization dashboard using Plotly and Dash",
        model="qwen2.5-coder:32b",
        priority=TaskPriority.NORMAL,
        tags=["visualization", "dashboard", "plotly"]
    ),
    TaskRequest(
        task_id="",
        prompt="Implement a RESTful API for user authentication with JWT tokens",
        model="qwen2.5-coder:32b",
        priority=TaskPriority.URGENT,
        tags=["api", "auth", "jwt"]
    )
]

# Submit all tasks
submitted_tasks = []
for task in tasks:
    task_id = manager.submit_task(task)
    submitted_tasks.append(task_id)
    print(f"Submitted task: {task_id}")

# Monitor all tasks
print("\nMonitoring task progress...")
completed_tasks = 0

while completed_tasks < len(submitted_tasks):
    for task_id in submitted_tasks:
        status = manager.get_task_status(task_id)
        if status and status.status.value == "SUCCESS":
            completed_tasks += 1
            print(f"✅ Task {task_id} completed in {status.execution_time:.2f}s")
        elif status and status.status.value == "FAILURE":
            completed_tasks += 1
            print(f"❌ Task {task_id} failed: {status.error}")

    time.sleep(5)

print(f"\nAll {completed_tasks} tasks completed!")

# Get queue statistics
queue_info = manager.get_queue_info()
print(f"Queue Statistics: {queue_info}")
```

## Demo 5: Full Claude Orchestration

Complete workflow showing Claude orchestrating the entire pipeline:

```python
import requests
import json
import time

class ClaudeOrchestrator:
    def __init__(self):
        self.enhanced_proxy_url = "http://localhost:8801"
        self.monitoring_url = "http://localhost:8000"

    def execute_with_review(self, prompt: str, model: str = "qwen2.5-coder:32b"):
        """Execute task with automatic review"""

        # Step 1: Submit task to local LLM
        print("🚀 Submitting task to local LLM...")
        task_response = requests.post(f"{self.enhanced_proxy_url}/execute", json={
            "prompt": prompt,
            "model": model,
            "temperature": 0.1,
            "save_to_file": True,
            "task_name": "claude_orchestrated",
            "priority": "high"
        })

        task = task_response.json()
        task_id = task["task_id"]
        print(f"Task ID: {task_id}")

        # Step 2: Wait for completion
        print("⏳ Waiting for task completion...")
        while True:
            status_response = requests.get(f"{self.enhanced_proxy_url}/tasks/{task_id}")
            status = status_response.json()

            if status["status"] == "completed":
                print(f"✅ Task completed in {status['execution_time']:.2f}s")
                break
            elif status["status"] == "failed":
                print(f"❌ Task failed: {status['error']}")
                return None

            time.sleep(2)

        # Step 3: Automated review
        print("🔍 Conducting automated code review...")
        from reviewer.review_agent import CodeReviewer
        reviewer = CodeReviewer()
        review_report = reviewer.review_code(task_id, status["response"], "python")

        print(f"Review Score: {review_report.score}/1.0")
        print(f"Issues Found: {len(review_report.issues)}")
        print(f"Strengths: {len(review_report.strengths)}")

        # Step 4: Claude's assessment
        print("🧠 Claude's final assessment...")
        assessment = self._claude_assessment(status["response"], review_report)

        return {
            "task_id": task_id,
            "code": status["response"],
            "file_path": status["file_path"],
            "review_report": review_report,
            "claude_assessment": assessment,
            "execution_time": status["execution_time"]
        }

    def _claude_assessment(self, code: str, review_report):
        """Claude's final assessment"""
        # This would normally call Claude API
        # For demo, simulate assessment
        issues_critical = [i for i in review_report.issues if i.severity == "critical"]

        if issues_critical:
            return {
                "decision": "FAIL",
                "reason": f"Found {len(issues_critical)} critical issues",
                "next_action": "Regenerate with fixes"
            }
        elif review_report.score < 0.7:
            return {
                "decision": "NEEDS_REVISION",
                "reason": f"Quality score {review_report.score} below threshold",
                "next_action": "Request improvements"
            }
        else:
            return {
                "decision": "PASS",
                "reason": f"Code meets quality standards (score: {review_report.score})",
                "next_action": "Ready for integration"
            }

# Demo usage
orchestrator = ClaudeOrchestrator()

# Complex task requiring orchestration
prompt = """
Create a complete Python microservice for managing a book library with the following requirements:

1. Use FastAPI for the web framework
2. Include SQLAlchemy for database ORM
3. Implement full CRUD operations for books
4. Add user authentication and authorization
5. Include input validation and error handling
6. Add comprehensive API documentation
7. Write unit tests for all endpoints
8. Include Docker configuration
9. Add logging and monitoring capabilities
10. Follow Python best practices and type hints

The system should be production-ready with proper error handling, security measures, and documentation.
"""

print("🎭 Claude + Ollama Fusion System Demo")
print("=" * 50)

result = orchestrator.execute_with_review(prompt)

if result:
    print(f"\n📊 FINAL RESULTS:")
    print(f"Task ID: {result['task_id']}")
    print(f"Execution Time: {result['execution_time']:.2f}s")
    print(f"Code Length: {len(result['code'])} characters")
    print(f"Review Score: {result['review_report'].score}/1.0")
    print(f"Claude Decision: {result['claude_assessment']['decision']}")
    print(f"Next Action: {result['claude_assessment']['next_action']}")
    print(f"Output File: {result['file_path']}")
```

## Demo 6: Monitoring Dashboard

Access the monitoring dashboard:

1. **Prometheus Metrics**: http://localhost:9090
2. **Grafana Dashboard**: http://localhost:3000 (admin/admin123)
3. **Health Checks**: http://localhost:8801/health
4. **API Documentation**: http://localhost:8801/docs

### Key Metrics to Monitor:

- **Request Rate**: `claude_ollama_requests_total`
- **Response Time**: `claude_ollama_request_duration_seconds`
- **System Resources**: CPU, Memory, Disk usage
- **Queue Performance**: Task queue size and processing time
- **Error Rates**: Failed tasks and API errors

## Production Deployment

For production deployment using Docker Compose:

```bash
# Start all services
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f enhanced-proxy

# Scale workers
docker-compose up -d --scale celery-worker=4

# Stop services
docker-compose down
```

## Performance Benchmarks

Typical performance characteristics:

| Operation | Response Time | Throughput |
|-----------|---------------|------------|
| Simple Code Gen | 2-5s | 20 req/min |
| Complex Algorithm | 10-30s | 5 req/min |
| Code Review | 1-3s | 30 req/min |
| Queue Processing | N/A | 100 tasks/hour |

## Troubleshooting

Common issues and solutions:

1. **Ollama Connection Failed**:
   ```bash
   ollama list
   ollama serve
   ```

2. **Redis Connection Error**:
   ```bash
   redis-cli ping
   ```

3. **High Memory Usage**:
   - Reduce worker concurrency
   - Implement response streaming
   - Add memory limits

4. **Slow Response Times**:
   - Check model size (use smaller models for speed)
   - Implement caching
   - Use task queue for batch processing

## Next Steps

1. **Custom Models**: Add your own fine-tuned models
2. **Custom Prompts**: Create domain-specific prompt templates
3. **Integration**: Connect to your existing CI/CD pipeline
4. **Scaling**: Deploy to multiple nodes for high availability
5. **Monitoring**: Set up alerts and notifications