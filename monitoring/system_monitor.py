"""
Claude + Ollama Fusion System - Monitoring & Metrics
Real-time system monitoring, performance metrics, and health checks
"""

import os
import time
import psutil
import json
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import redis
import structlog
from prometheus_client import Counter, Histogram, Gauge, start_http_server

logger = structlog.get_logger()

# Prometheus Metrics
REQUEST_COUNT = Counter('claude_ollama_requests_total', 'Total requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('claude_ollama_request_duration_seconds', 'Request duration')
ACTIVE_CONNECTIONS = Gauge('claude_ollama_active_connections', 'Active connections')
SYSTEM_MEMORY_USAGE = Gauge('claude_ollama_memory_usage_bytes', 'System memory usage')
SYSTEM_CPU_USAGE = Gauge('claude_ollama_cpu_usage_percent', 'System CPU usage')
OLLAMA_RESPONSE_TIME = Histogram('claude_ollama_ollama_response_seconds', 'Ollama API response time')
TASK_EXECUTION_TIME = Histogram('claude_ollama_task_execution_seconds', 'Task execution time')
QUEUE_SIZE = Gauge('claude_ollama_queue_size', 'Task queue size')

class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class Metric:
    name: str
    value: float
    timestamp: datetime
    labels: Dict[str, str] = None
    unit: str = ""

    def __post_init__(self):
        if self.labels is None:
            self.labels = {}

@dataclass
class Alert:
    level: AlertLevel
    message: str
    source: str
    timestamp: datetime
    metadata: Dict[str, Any] = None
    resolved: bool = False
    resolved_at: Optional[datetime] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class MetricsCollector:
    """Collects system and application metrics"""

    def __init__(self, redis_url: str = "redis://localhost:6379/1"):
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        self.metrics_prefix = "claude_ollama:metrics:"
        self.alerts_prefix = "claude_ollama:alerts:"
        self.is_collecting = False
        self.collection_thread = None
        self.collection_interval = 30  # seconds
        self.metrics_handlers: List[Callable] = []

    def start_collection(self):
        """Start metrics collection in background"""
        if self.is_collecting:
            return

        self.is_collecting = True
        self.collection_thread = threading.Thread(target=self._collection_loop, daemon=True)
        self.collection_thread.start()
        logger.info("Metrics collection started", interval=self.collection_interval)

    def stop_collection(self):
        """Stop metrics collection"""
        self.is_collecting = False
        if self.collection_thread:
            self.collection_thread.join(timeout=5)
        logger.info("Metrics collection stopped")

    def _collection_loop(self):
        """Main collection loop"""
        while self.is_collecting:
            try:
                metrics = self.collect_system_metrics()
                self.store_metrics(metrics)

                # Check for alerts
                self.check_alerts(metrics)

                # Call custom handlers
                for handler in self.metrics_handlers:
                    try:
                        handler(metrics)
                    except Exception as e:
                        logger.error("Metrics handler error", error=str(e))

                time.sleep(self.collection_interval)

            except Exception as e:
                logger.error("Metrics collection error", error=str(e))
                time.sleep(5)  # Wait before retrying

    def collect_system_metrics(self) -> List[Metric]:
        """Collect system-level metrics"""
        timestamp = datetime.now()
        metrics = []

        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        metrics.append(Metric("cpu_usage_percent", cpu_percent, timestamp))
        SYSTEM_CPU_USAGE.set(cpu_percent)

        # Memory metrics
        memory = psutil.virtual_memory()
        metrics.append(Metric("memory_usage_bytes", memory.used, timestamp, unit="bytes"))
        metrics.append(Metric("memory_usage_percent", memory.percent, timestamp))
        SYSTEM_MEMORY_USAGE.set(memory.used)

        # Disk metrics
        disk = psutil.disk_usage('/')
        metrics.append(Metric("disk_usage_bytes", disk.used, timestamp, unit="bytes"))
        metrics.append(Metric("disk_usage_percent", (disk.used / disk.total) * 100, timestamp))

        # Network metrics
        network = psutil.net_io_counters()
        metrics.append(Metric("network_bytes_sent", network.bytes_sent, timestamp, unit="bytes"))
        metrics.append(Metric("network_bytes_recv", network.bytes_recv, timestamp, unit="bytes"))

        # Process metrics
        process = psutil.Process()
        metrics.append(Metric("process_memory_bytes", process.memory_info().rss, timestamp, unit="bytes"))
        metrics.append(Metric("process_cpu_percent", process.cpu_percent(), timestamp))

        # System load
        load_avg = os.getloadavg()
        metrics.append(Metric("load_average_1m", load_avg[0], timestamp))
        metrics.append(Metric("load_average_5m", load_avg[1], timestamp))
        metrics.append(Metric("load_average_15m", load_avg[2], timestamp))

        return metrics

    def collect_application_metrics(self) -> List[Metric]:
        """Collect application-specific metrics"""
        timestamp = datetime.now()
        metrics = []

        try:
            # Ollama connectivity
            import requests
            start_time = time.time()
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            ollama_response_time = time.time() - start_time

            metrics.append(Metric("ollama_response_time", ollama_response_time, timestamp, unit="seconds"))
            metrics.append(Metric("ollama_connected", 1 if response.status_code == 200 else 0, timestamp))
            OLLAMA_RESPONSE_TIME.observe(ollama_response_time)

            # Available models
            if response.status_code == 200:
                models = response.json().get("models", [])
                metrics.append(Metric("ollama_available_models", len(models), timestamp))

        except Exception as e:
            metrics.append(Metric("ollama_connected", 0, timestamp))
            logger.warning("Ollama health check failed", error=str(e))

        # Redis connectivity
        try:
            redis_info = self.redis_client.info()
            metrics.append(Metric("redis_connected_clients", redis_info.get('connected_clients', 0), timestamp))
            metrics.append(Metric("redis_used_memory", redis_info.get('used_memory', 0), timestamp, unit="bytes"))
        except Exception as e:
            logger.warning("Redis health check failed", error=str(e))

        # Queue metrics
        try:
            from tasks.queue_manager import RedisTaskQueue
            queue_manager = RedisTaskQueue()
            queue_stats = queue_manager.get_queue_stats()

            for key, value in queue_stats.items():
                if isinstance(value, (int, float)):
                    metrics.append(Metric(f"queue_{key}", value, timestamp))

            # Calculate total queue size
            total_queue_size = sum(value for key, value in queue_stats.items() if key.startswith('queue_'))
            metrics.append(Metric("queue_total_size", total_queue_size, timestamp))
            QUEUE_SIZE.set(total_queue_size)

        except Exception as e:
            logger.warning("Queue stats collection failed", error=str(e))

        return metrics

    def store_metrics(self, metrics: List[Metric]):
        """Store metrics in Redis"""
        pipe = self.redis_client.pipeline()

        for metric in metrics:
            key = f"{self.metrics_prefix}{metric.name}"
            value_data = {
                "value": metric.value,
                "timestamp": metric.timestamp.isoformat(),
                "labels": json.dumps(metric.labels),
                "unit": metric.unit
            }

            # Store in time series
            pipe.zadd(key, {json.dumps(value_data): metric.timestamp.timestamp()})

            # Keep only last 1000 data points per metric
            pipe.zremrangebyrank(key, 0, -1001)

        pipe.execute()

    def get_metrics(self, metric_name: str, start_time: Optional[datetime] = None,
                   end_time: Optional[datetime] = None, limit: int = 100) -> List[Metric]:
        """Retrieve metrics from storage"""
        key = f"{self.metrics_prefix}{metric_name}"

        if start_time and end_time:
            start_score = start_time.timestamp()
            end_score = end_time.timestamp()
            data = self.redis_client.zrangebyscore(key, start_score, end_score, start=0, num=limit)
        else:
            data = self.redis_client.zrevrange(key, 0, limit - 1)

        metrics = []
        for item in data:
            try:
                value_data = json.loads(item)
                metric = Metric(
                    name=metric_name,
                    value=value_data["value"],
                    timestamp=datetime.fromisoformat(value_data["timestamp"]),
                    labels=json.loads(value_data.get("labels", "{}")),
                    unit=value_data.get("unit", "")
                )
                metrics.append(metric)
            except (json.JSONDecodeError, KeyError, ValueError) as e:
                logger.warning("Failed to parse metric data", error=str(e))

        return metrics

    def add_metrics_handler(self, handler: Callable[[List[Metric]], None]):
        """Add custom metrics handler"""
        self.metrics_handlers.append(handler)

class AlertManager:
    """Manages system alerts and notifications"""

    def __init__(self, redis_url: str = "redis://localhost:6379/1"):
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        self.alert_rules = self._load_default_rules()
        self.active_alerts: Dict[str, Alert] = {}

    def _load_default_rules(self) -> List[Dict[str, Any]]:
        """Load default alert rules"""
        return [
            {
                "name": "high_cpu_usage",
                "metric": "cpu_usage_percent",
                "condition": "greater_than",
                "threshold": 80,
                "level": AlertLevel.WARNING,
                "duration": 300,  # 5 minutes
                "message": "CPU usage is above 80%"
            },
            {
                "name": "high_memory_usage",
                "metric": "memory_usage_percent",
                "condition": "greater_than",
                "threshold": 90,
                "level": AlertLevel.ERROR,
                "duration": 180,  # 3 minutes
                "message": "Memory usage is above 90%"
            },
            {
                "name": "ollama_down",
                "metric": "ollama_connected",
                "condition": "equals",
                "threshold": 0,
                "level": AlertLevel.CRITICAL,
                "duration": 60,  # 1 minute
                "message": "Ollama service is down"
            },
            {
                "name": "high_queue_size",
                "metric": "queue_total_size",
                "condition": "greater_than",
                "threshold": 100,
                "level": AlertLevel.WARNING,
                "duration": 300,
                "message": "Task queue size is above 100"
            },
            {
                "name": "disk_space_low",
                "metric": "disk_usage_percent",
                "condition": "greater_than",
                "threshold": 95,
                "level": AlertLevel.CRITICAL,
                "duration": 60,
                "message": "Disk usage is above 95%"
            }
        ]

    def check_alerts(self, metrics: List[Metric]):
        """Check metrics against alert rules"""
        current_time = datetime.now()
        metrics_dict = {metric.name: metric for metric in metrics}

        for rule in self.alert_rules:
            try:
                self._check_rule(rule, metrics_dict, current_time)
            except Exception as e:
                logger.error("Alert rule check failed", rule=rule["name"], error=str(e))

    def _check_rule(self, rule: Dict[str, Any], metrics: Dict[str, Metric], current_time: datetime):
        """Check individual alert rule"""
        metric_name = rule["metric"]
        if metric_name not in metrics:
            return

        metric = metrics[metric_name]
        threshold = rule["threshold"]
        condition = rule["condition"]

        # Evaluate condition
        triggered = False
        if condition == "greater_than":
            triggered = metric.value > threshold
        elif condition == "less_than":
            triggered = metric.value < threshold
        elif condition == "equals":
            triggered = metric.value == threshold

        alert_key = f"alert:{rule['name']}"

        if triggered:
            # Check if alert is already active
            if alert_key not in self.active_alerts:
                # New alert
                alert = Alert(
                    level=rule["level"],
                    message=rule["message"],
                    source=rule["name"],
                    timestamp=current_time,
                    metadata={
                        "metric": metric_name,
                        "value": metric.value,
                        "threshold": threshold
                    }
                )
                self.active_alerts[alert_key] = alert
                self.store_alert(alert)
                logger.warning("Alert triggered",
                             rule=rule["name"],
                             level=alert.level.value,
                             message=alert.message)

        else:
            # Alert condition resolved
            if alert_key in self.active_alerts:
                alert = self.active_alerts[alert_key]
                alert.resolved = True
                alert.resolved_at = current_time
                self.store_alert(alert)
                del self.active_alerts[alert_key]
                logger.info("Alert resolved",
                           rule=rule["name"],
                           duration=(current_time - alert.timestamp).total_seconds())

    def store_alert(self, alert: Alert):
        """Store alert in Redis"""
        alert_key = f"{self.alerts_prefix}{alert.source}:{alert.timestamp.isoformat()}"
        alert_data = asdict(alert)
        alert_data['timestamp'] = alert.timestamp.isoformat()
        if alert.resolved_at:
            alert_data['resolved_at'] = alert.resolved_at.isoformat()

        self.redis_client.setex(
            alert_key,
            timedelta(days=7),  # Keep alerts for 7 days
            json.dumps(alert_data)
        )

    def get_active_alerts(self) -> List[Alert]:
        """Get currently active alerts"""
        return list(self.active_alerts.values())

    def get_alert_history(self, limit: int = 100) -> List[Alert]:
        """Get alert history"""
        pattern = f"{self.alerts_prefix}*"
        keys = self.redis_client.keys(pattern)

        alerts = []
        for key in sorted(keys, reverse=True)[:limit]:
            try:
                alert_data = json.loads(self.redis_client.get(key))
                alert = Alert(
                    level=AlertLevel(alert_data['level']),
                    message=alert_data['message'],
                    source=alert_data['source'],
                    timestamp=datetime.fromisoformat(alert_data['timestamp']),
                    metadata=alert_data.get('metadata', {}),
                    resolved=alert_data.get('resolved', False),
                    resolved_at=datetime.fromisoformat(alert_data['resolved_at']) if alert_data.get('resolved_at') else None
                )
                alerts.append(alert)
            except (json.JSONDecodeError, KeyError, ValueError) as e:
                logger.warning("Failed to parse alert data", error=str(e))

        return alerts

class HealthChecker:
    """System health checks"""

    def __init__(self):
        self.checks = {
            "ollama": self._check_ollama,
            "redis": self._check_redis,
            "disk_space": self._check_disk_space,
            "memory": self._check_memory,
            "queue_system": self._check_queue_system
        }

    def check_health(self) -> Dict[str, Any]:
        """Perform all health checks"""
        results = {}
        overall_healthy = True

        for check_name, check_func in self.checks.items():
            try:
                result = check_func()
                results[check_name] = result
                if not result.get("healthy", False):
                    overall_healthy = False
            except Exception as e:
                results[check_name] = {
                    "healthy": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                }
                overall_healthy = False

        results["overall"] = {
            "healthy": overall_healthy,
            "timestamp": datetime.now().isoformat()
        }

        return results

    def _check_ollama(self) -> Dict[str, Any]:
        """Check Ollama service health"""
        try:
            import requests
            start_time = time.time()
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            response_time = time.time() - start_time

            if response.status_code == 200:
                models = response.json().get("models", [])
                return {
                    "healthy": True,
                    "response_time": response_time,
                    "available_models": len(models),
                    "models": [model["name"] for model in models[:5]],  # First 5 models
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {
                    "healthy": False,
                    "error": f"HTTP {response.status_code}",
                    "timestamp": datetime.now().isoformat()
                }
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

    def _check_redis(self) -> Dict[str, Any]:
        """Check Redis service health"""
        try:
            client = redis.from_url("redis://localhost:6379/1", decode_responses=True)
            info = client.info()
            ping = client.ping()

            return {
                "healthy": ping,
                "connected_clients": info.get('connected_clients', 0),
                "used_memory": info.get('used_memory', 0),
                "uptime_seconds:": info.get('uptime_in_seconds', 0),
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

    def _check_disk_space(self) -> Dict[str, Any]:
        """Check disk space availability"""
        try:
            disk = psutil.disk_usage('/')
            free_percent = (disk.free / disk.total) * 100

            return {
                "healthy": free_percent > 10,  # At least 10% free
                "total_gb": disk.total / (1024**3),
                "used_gb": disk.used / (1024**3),
                "free_gb": disk.free / (1024**3),
                "usage_percent": (disk.used / disk.total) * 100,
                "free_percent": free_percent,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

    def _check_memory(self) -> Dict[str, Any]:
        """Check memory availability"""
        try:
            memory = psutil.virtual_memory()
            return {
                "healthy": memory.percent < 95,  # Less than 95% used
                "total_gb": memory.total / (1024**3),
                "available_gb": memory.available / (1024**3),
                "usage_percent": memory.percent,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

    def _check_queue_system(self) -> Dict[str, Any]:
        """Check queue system health"""
        try:
            from tasks.queue_manager import RedisTaskQueue
            queue_manager = RedisTaskQueue()
            stats = queue_manager.get_queue_stats()

            total_tasks = stats.get("total_tasks", 0)
            completed_tasks = stats.get("completed_tasks", 0)
            failed_tasks = stats.get("failed_tasks", 0)

            return {
                "healthy": True,
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "failed_tasks": failed_tasks,
                "success_rate": completed_tasks / max(total_tasks, 1),
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "healthy": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

class SystemMonitor:
    """Main monitoring system coordinator"""

    def __init__(self, redis_url: str = "redis://localhost:6379/1"):
        self.metrics_collector = MetricsCollector(redis_url)
        self.alert_manager = AlertManager(redis_url)
        self.health_checker = HealthChecker()
        self.is_running = False

    def start(self, prometheus_port: int = 8000):
        """Start monitoring system"""
        logger.info("Starting system monitor", prometheus_port=prometheus_port)

        # Start Prometheus metrics server
        start_http_server(prometheus_port)

        # Start metrics collection
        self.metrics_collector.start_collection()

        # Add application metrics handler
        self.metrics_collector.add_metrics_handler(self._handle_application_metrics)

        self.is_running = True
        logger.info("System monitor started successfully")

    def stop(self):
        """Stop monitoring system"""
        logger.info("Stopping system monitor")
        self.metrics_collector.stop_collection()
        self.is_running = False
        logger.info("System monitor stopped")

    def _handle_application_metrics(self, system_metrics: List[Metric]):
        """Handle application-specific metrics"""
        app_metrics = self.metrics_collector.collect_application_metrics()
        all_metrics = system_metrics + app_metrics

        # Store all metrics
        self.metrics_collector.store_metrics(all_metrics)

        # Check alerts
        self.alert_manager.check_alerts(all_metrics)

    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get comprehensive dashboard data"""
        # Health checks
        health = self.health_checker.check_health()

        # Active alerts
        active_alerts = self.alert_manager.get_active_alerts()

        # Recent metrics
        current_time = datetime.now()
        hour_ago = current_time - timedelta(hours=1)

        cpu_metrics = self.metrics_collector.get_metrics("cpu_usage_percent", hour_ago, current_time, 60)
        memory_metrics = self.metrics_collector.get_metrics("memory_usage_percent", hour_ago, current_time, 60)

        return {
            "health": health,
            "active_alerts": [asdict(alert) for alert in active_alerts],
            "metrics_summary": {
                "current_cpu": cpu_metrics[0].value if cpu_metrics else 0,
                "current_memory": memory_metrics[0].value if memory_metrics else 0,
                "cpu_trend": [m.value for m in cpu_metrics[-10:]],
                "memory_trend": [m.value for m in memory_metrics[-10:]]
            },
            "timestamp": current_time.isoformat()
        }

# Example usage
if __name__ == "__main__":
    # Initialize and start monitoring
    monitor = SystemMonitor()

    try:
        monitor.start(prometheus_port=8000)
        logger.info("Monitoring system started. Press Ctrl+C to stop.")

        # Keep running
        while True:
            time.sleep(60)

            # Print dashboard data every minute
            dashboard_data = monitor.get_dashboard_data()
            print(f"System Health: {dashboard_data['health']['overall']['healthy']}")
            print(f"Active Alerts: {len(dashboard_data['active_alerts'])}")
            print(f"CPU Usage: {dashboard_data['metrics_summary']['current_cpu']:.1f}%")
            print(f"Memory Usage: {dashboard_data['metrics_summary']['current_memory']:.1f}%")
            print("-" * 50)

    except KeyboardInterrupt:
        logger.info("Shutting down monitoring system...")
    finally:
        monitor.stop()