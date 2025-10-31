#!/usr/bin/env python3
"""
Claude-Ollama Fusion Engine v2 - 监控Dashboard
提供Web界面来监控和可视化系统状态
"""

import os
import sys
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import asdict

# 添加路径
sys.path.insert(0, str(Path(__file__).parent))

try:
    from flask import Flask, render_template, jsonify, request
    from flask_cors import CORS
except ImportError:
    print("❌ 需要安装 Flask 和 Flask-CORS: pip install flask flask-cors")
    sys.exit(1)

from fusion_engine.v2 import FusionEngine, create_engine

class DashboardApp:
    """Dashboard应用类"""

    def __init__(self, engine: FusionEngine):
        self.engine = engine
        self.app = Flask(__name__,
                        template_folder=str(Path(__file__).parent / "templates"),
                        static_folder=str(Path(__file__).parent / "static"))

        # 允许跨域请求
        CORS(self.app)

        # 注册路由
        self._register_routes()

    def _register_routes(self):
        """注册所有路由"""

        @self.app.route('/')
        def index():
            """主页"""
            return render_template('index.html')

        @self.app.route('/api/status')
        def get_status():
            """获取系统状态"""
            try:
                status = self.engine.get_status()
                return jsonify({
                    "success": True,
                    "data": status,
                    "timestamp": datetime.now().isoformat()
                })
            except Exception as e:
                return jsonify({
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

        @self.app.route('/api/tasks')
        def get_tasks():
            """获取任务列表"""
            try:
                limit = request.args.get('limit', 10, type=int)
                tasks = self.engine.list_tasks(limit)
                return jsonify({
                    "success": True,
                    "data": tasks,
                    "count": len(tasks),
                    "timestamp": datetime.now().isoformat()
                })
            except Exception as e:
                return jsonify({
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

        @self.app.route('/api/tasks/<task_id>')
        def get_task_detail(task_id):
            """获取任务详情"""
            try:
                detail = self.engine.get_task_details(task_id)
                if detail:
                    return jsonify({
                        "success": True,
                        "data": detail,
                        "timestamp": datetime.now().isoformat()
                    })
                else:
                    return jsonify({
                        "success": False,
                        "error": "Task not found",
                        "timestamp": datetime.now().isoformat()
                    })
            except Exception as e:
                return jsonify({
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

        @self.app.route('/api/metrics')
        def get_metrics():
            """获取性能指标"""
            try:
                days = request.args.get('days', 7, type=int)
                metrics = self.engine.get_metrics(days)
                return jsonify({
                    "success": True,
                    "data": metrics,
                    "timestamp": datetime.now().isoformat()
                })
            except Exception as e:
                return jsonify({
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

        @self.app.route('/api/health')
        def health_check():
            """健康检查"""
            try:
                status = self.engine.get_status()
                return jsonify({
                    "status": "healthy",
                    "engine": status["engine"]["version"],
                    "models": status["models"],
                    "timestamp": datetime.now().isoformat()
                })
            except Exception as e:
                return jsonify({
                    "status": "unhealthy",
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

        @self.app.route('/api/run_task', methods=['POST'])
        def run_task():
            """运行新任务"""
            try:
                data = request.get_json()
                if not data or 'requirement' not in data:
                    return jsonify({
                        "success": False,
                        "error": "Requirement is required",
                        "timestamp": datetime.now().isoformat()
                    })

                requirement = data['requirement']
                mode = data.get('mode', 'auto')
                kwargs = {k: v for k, v in data.items()
                         if k not in ['requirement', 'mode']}

                # 执行任务
                result = self.engine.run(requirement, mode, **kwargs)

                return jsonify({
                    "success": True,
                    "data": {
                        "task_id": result.task_id,
                        "summary": asdict(result),
                        "timestamp": datetime.now().isoformat()
                    }
                })

            except Exception as e:
                return jsonify({
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

    def run(self, host='0.0.0.0', port=8080, debug=False):
        """运行Dashboard"""
        print(f"🌐 启动Fusion Engine Dashboard...")
        print(f"📍 访问地址: http://localhost:{port}")
        print(f"🔧 引擎版本: {self.engine.version}")
        print(f"⏹️  服务端口: {port}")

        self.app.run(host=host, port=port, debug=debug)

# 创建必要的目录和文件
def setup_dashboard():
    """设置Dashboard环境"""
    base_dir = Path(__file__).parent

    # 创建目录
    templates_dir = base_dir / "templates"
    static_dir = base_dir / "static"
    css_dir = static_dir / "css"
    js_dir = static_dir / "js"

    for dir_path in [templates_dir, static_dir, css_dir, js_dir]:
        dir_path.mkdir(parents=True, exist_ok=True)

    # 创建CSS文件
    css_file = css_dir / "style.css"
    if not css_file.exists():
        css_file.write_text("""
/* Fusion Engine Dashboard CSS */
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    min-height: 100vh;
    color: #333;
}

.container {
    max-width: 1200px;
    margin: 0 auto;
    padding: 20px;
}

/* Header */
.header {
    background: rgba(255, 255, 255, 0.95);
    border-radius: 15px;
    padding: 30px;
    margin-bottom: 30px;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
    backdrop-filter: blur(10px);
}

.header h1 {
    color: #333;
    margin-bottom: 10px;
    font-size: 2.5em;
}

.header p {
    color: #666;
    font-size: 1.1em;
}

/* Cards */
.card {
    background: rgba(255, 255, 255, 0.95);
    border-radius: 15px;
    padding: 25px;
    margin-bottom: 25px;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
    backdrop-filter: blur(10px);
    transition: transform 0.3s ease;
}

.card:hover {
    transform: translateY(-5px);
}

.card h2 {
    color: #333;
    margin-bottom: 20px;
    font-size: 1.5em;
    display: flex;
    align-items: center;
}

.card h2::before {
    content: "🎯";
    margin-right: 10px;
}

/* Status Grid */
.status-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
    gap: 20px;
    margin-bottom: 30px;
}

.status-item {
    background: rgba(255, 255, 255, 0.95);
    border-radius: 12px;
    padding: 20px;
    text-align: center;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
}

.status-value {
    font-size: 2em;
    font-weight: bold;
    color: #4CAF50;
    margin-bottom: 5px;
}

.status-label {
    color: #666;
    font-size: 0.9em;
}

/* Tables */
.table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 15px;
}

.table th, .table td {
    padding: 12px;
    text-align: left;
    border-bottom: 1px solid #ddd;
}

.table th {
    background: #f5f5f5;
    font-weight: 600;
}

/* Buttons */
.btn {
    background: #4CAF50;
    color: white;
    border: none;
    padding: 12px 24px;
    border-radius: 8px;
    cursor: pointer;
    font-size: 14px;
    text-decoration: none;
    display: inline-block;
    transition: all 0.3s ease;
}

.btn:hover {
    background: #45a049;
    transform: translateY(-2px);
}

.btn-secondary {
    background: #2196F3;
}

.btn-secondary:hover {
    background: #1976D2;
}

.btn-danger {
    background: #f44336;
}

.btn-danger:hover {
    background: #da190b;
}

/* Forms */
.form-group {
    margin-bottom: 20px;
}

.form-group label {
    display: block;
    margin-bottom: 5px;
    font-weight: 600;
    color: #333;
}

.form-control {
    width: 100%;
    padding: 12px;
    border: 1px solid #ddd;
    border-radius: 8px;
    font-size: 14px;
    transition: border-color 0.3s ease;
}

.form-control:focus {
    outline: none;
    border-color: #4CAF50;
}

/* Progress Bar */
.progress {
    width: 100%;
    height: 8px;
    background: #e0e0e0;
    border-radius: 4px;
    overflow: hidden;
}

.progress-bar {
    height: 100%;
    background: linear-gradient(90deg, #4CAF50, #8BC34A);
    border-radius: 4px;
    transition: width 0.3s ease;
}

/* Status Indicators */
.status-indicator {
    display: inline-block;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    margin-right: 8px;
}

.status-success {
    background: #4CAF50;
    box-shadow: 0 0 5px #4CAF50;
}

.status-warning {
    background: #ff9800;
    box-shadow: 0 0 5px #ff9800;
}

.status-error {
    background: #f44336;
    box-shadow: 0 0 5px #f44336;
}

/* Loading */
.loading {
    text-align: center;
    padding: 20px;
}

.spinner {
    border: 4px solid #f3f3f3;
    border-top: 4px solid #4CAF50;
    border-radius: 50%;
    width: 40px;
    height: 40px;
    animation: spin 1s linear infinite;
    margin: 0 auto 15px;
}

@keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
}

/* Responsive */
@media (max-width: 768px) {
    .container {
        padding: 10px;
    }

    .header h1 {
        font-size: 2em;
    }

    .status-grid {
        grid-template-columns: 1fr;
    }

    .card {
        padding: 20px;
    }
}
""")

    # 创建HTML模板文件
    index_file = templates_dir / "index.html"
    if not index_file.exists():
        index_file.write_text("""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Claude-Ollama Fusion Engine v2 Dashboard</title>
    <link rel="stylesheet" href="/static/css/style.css">
</head>
<body>
    <div class="container">
        <!-- Header -->
        <div class="header">
            <h1>🤖 Claude-Ollama Fusion Engine v2</h1>
            <p>企业级AI协作开发系统监控面板</p>
        </div>

        <!-- Status Grid -->
        <div class="status-grid" id="statusGrid">
            <div class="status-item">
                <div class="status-value" id="totalTasks">-</div>
                <div class="status-label">总任务数</div>
            </div>
            <div class="status-item">
                <div class="status-value" id="completedTasks">-</div>
                <div class="status-label">完成任务</div>
            </div>
            <div class="status-item">
                <div class="status-value" id="successRate">-</div>
                <div class="status-label">成功率</div>
            </div>
            <div class="status-item">
                <div class="status-value" id="avgQuality">-</div>
                <div class="status-label">平均质量</div>
            </div>
        </div>

        <!-- Quick Actions -->
        <div class="card">
            <h2>⚡ 快速操作</h2>
            <div id="quickActions">
                <button class="btn" onclick="runTask()">🚀 运行新任务</button>
                <button class="btn btn-secondary" onclick="refreshStatus()">🔄 刷新状态</button>
                <button class="btn btn-secondary" onclick="viewMetrics()">📊 查看指标</button>
            </div>
        </div>

        <!-- Recent Tasks -->
        <div class="card">
            <h2>📝 最近任务</h2>
            <div id="recentTasks">
                <div class="loading">
                    <div class="spinner"></div>
                    <p>加载任务列表中...</p>
                </div>
            </div>
        </div>

        <!-- System Status -->
        <div class="card">
            <h2>🔧 系统状态</h2>
            <div id="systemStatus">
                <div class="loading">
                    <div class="spinner"></div>
                    <p>检查系统状态中...</p>
                </div>
            </div>
        </div>
    </div>

    <!-- Task Modal -->
    <div id="taskModal" style="display: none;">
        <div class="modal-content">
            <h3>🚀 运行新任务</h3>
            <form id="taskForm">
                <div class="form-group">
                    <label for="requirement">需求描述:</label>
                    <textarea id="requirement" class="form-control" rows="4"
                              placeholder="请描述您的开发需求..." required></textarea>
                </div>
                <div class="form-group">
                    <label for="mode">执行模式:</label>
                    <select id="mode" class="form-control">
                        <option value="auto">自动模式</option>
                        <option value="single">单次执行</option>
                        <option value="interactive">交互模式</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="qualityThreshold">质量阈值:</label>
                    <input type="range" id="qualityThreshold" class="form-control"
                           min="0.5" max="1.0" step="0.05" value="0.8">
                    <span id="qualityValue">0.8</span>
                </div>
                <div class="form-group">
                    <label for="maxIterations">最大迭代次数:</label>
                    <input type="number" id="maxIterations" class="form-control"
                           value="3" min="1" max="5">
                </div>
                <div style="text-align: center; margin-top: 20px;">
                    <button type="submit" class="btn">开始执行</button>
                    <button type="button" class="btn btn-secondary" onclick="closeModal()">取消</button>
                </div>
            </form>
        </div>
    </div>

    <script>
        // 全局变量
        let engineStatus = null;

        // 页面加载完成后初始化
        document.addEventListener('DOMContentLoaded', function() {
            refreshStatus();
            loadRecentTasks();

            // 定时刷新
            setInterval(refreshStatus, 30000); // 每30秒刷新一次
        });

        // 刷新状态
        async function refreshStatus() {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();

                if (data.success) {
                    updateStatusDisplay(data.data);
                    engineStatus = data.data;
                } else {
                    showError('获取状态失败: ' + data.error);
                }
            } catch (error) {
                showError('网络错误: ' + error.message);
            }
        }

        // 更新状态显示
        function updateStatusDisplay(status) {
            document.getElementById('totalTasks').textContent = status.tasks.total_tasks || 0;
            document.getElementById('completedTasks').textContent = status.tasks.completed_tasks || 0;
            document.getElementById('successRate').textContent =
                (status.tasks.success_rate * 100).toFixed(1) + '%';
            document.getElementById('avgQuality').textContent =
                (status.tasks.average_quality || 0).toFixed(2);

            updateSystemStatus(status);
        }

        // 更新系统状态
        function updateSystemStatus(status) {
            const modelsStatus = status.models;
            let modelHtml = '<h4>🤖 模型状态</h4><div style="display: flex; gap: 20px;">';

            for (const [provider, isHealthy] of Object.entries(modelsStatus)) {
                const statusClass = isHealthy ? 'status-success' : 'status-error';
                const statusText = isHealthy ? '正常' : '异常';

                modelHtml += `<div><span class="status-indicator ${statusClass}"></span><strong>${provider}:</strong> ${statusText}</div>`;
            }

            modelHtml += '</div>';

            const systemStatusDiv = document.getElementById('systemStatus');
            systemStatusDiv.innerHTML = modelHtml;
        }

        // 加载最近任务
        async function loadRecentTasks() {
            try {
                const response = await fetch('/api/tasks?limit=5');
                const data = await response.json();

                if (data.success) {
                    displayRecentTasks(data.data);
                } else {
                    showError('获取任务失败: ' + data.error);
                }
            } catch (error) {
                showError('网络错误: ' + error.message);
            }
        }

        // 显示最近任务
        function displayRecentTasks(tasks) {
            if (tasks.length === 0) {
                document.getElementById('recentTasks').innerHTML = '<p>暂无任务</p>';
                return;
            }

            let tableHtml = `
                <table class="table">
                    <thead>
                        <tr>
                            <th>任务ID</th>
                            <th>状态</th>
                            <th>质量评分</th>
                            <th>创建时间</th>
                            <th>操作</th>
                        </tr>
                    </thead>
                    <tbody>
            `;

            tasks.forEach(task => {
                const statusClass = getStatusClass(task.status);
                tableHtml += `
                    <tr>
                        <td>${task.task_id}</td>
                        <td><span class="status-indicator ${statusClass}"></span>${task.status}</td>
                        <td>${task.quality_score.toFixed(2)}</td>
                        <td>${new Date(task.created_at).toLocaleString()}</td>
                        <td>
                            <button class="btn btn-secondary" onclick="viewTaskDetail('${task.task_id}')">
                                详情
                            </button>
                        </td>
                    </tr>
                `;
            });

            tableHtml += '</tbody></table>';
            document.getElementById('recentTasks').innerHTML = tableHtml;
        }

        // 获取状态样式类
        function getStatusClass(status) {
            switch (status.toLowerCase()) {
                case 'completed': return 'status-success';
                case 'failed': return 'status-error';
                case 'executing': case 'reviewing': return 'status-warning';
                default: return 'status-warning';
            }
        }

        // 查看任务详情
        async function viewTaskDetail(taskId) {
            try {
                const response = await fetch(`/api/tasks/${taskId}`);
                const data = await response.json();

                if (data.success) {
                    showTaskDetailModal(data.data);
                } else {
                    showError('获取任务详情失败: ' + data.error);
                }
            } catch (error) {
                showError('网络错误: ' + error.message);
            }
        }

        // 显示任务详情模态框
        function showTaskDetailModal(task) {
            // 这里可以实现一个详细的任务详情模态框
            alert(`任务详情:\\nID: ${task.task_id}\\n状态: ${task.status}\\n需求: ${task.user_requirement}`);
        }

        // 运行新任务
        function runTask() {
            document.getElementById('taskModal').style.display = 'block';
        }

        // 关闭模态框
        function closeModal() {
            document.getElementById('taskModal').style.display = 'none';
        }

        // 提交任务表单
        document.getElementById('taskForm').addEventListener('submit', async function(e) {
            e.preventDefault();

            const formData = {
                requirement: document.getElementById('requirement').value,
                mode: document.getElementById('mode').value,
                quality_threshold: parseFloat(document.getElementById('qualityThreshold').value),
                max_iterations: parseInt(document.getElementById('maxIterations').value)
            };

            try {
                const response = await fetch('/api/run_task', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(formData)
                });

                const data = await response.json();

                if (data.success) {
                    alert('任务提交成功！任务ID: ' + data.data.task_id);
                    closeModal();
                    refreshStatus();
                    loadRecentTasks();
                } else {
                    showError('任务提交失败: ' + data.error);
                }
            } catch (error) {
                showError('网络错误: ' + error.message);
            }
        });

        // 质量阈值滑块
        document.getElementById('qualityThreshold').addEventListener('input', function(e) {
            document.getElementById('qualityValue').textContent = e.target.value;
        });

        // 查看指标
        async function viewMetrics() {
            try {
                const response = await fetch('/api/metrics?days=7');
                const data = await response.json();

                if (data.success) {
                    showMetricsModal(data.data);
                } else {
                    showError('获取指标失败: ' + data.error);
                }
            } catch (error) {
                showError('网络错误: ' + error.message);
            }
        }

        // 显示指标模态框
        function showMetricsModal(metrics) {
            let metricsHtml = '<h4>📊 性能指标 (最近7天)</h4>';
            metricsHtml += `<p>总任务: ${metrics.overview.total_tasks}</p>`;
            metricsHtml += `<p>成功率: ${(metrics.overview.success_rate * 100).toFixed(1)}%</p>`;
            metricsHtml += `<p>平均耗时: ${metrics.performance.average_duration.toFixed(2)}秒</p>`;
            metricsHtml += `<p>平均质量: ${metrics.performance.average_quality.toFixed(2)}</p>`;

            alert(metricsHtml);
        }

        // 显示错误信息
        function showError(message) {
            console.error('Dashboard Error:', message);
            // 这里可以实现一个更友好的错误提示组件
        }

        // 点击模态框外部关闭
        window.onclick = function(event) {
            const modal = document.getElementById('taskModal');
            if (event.target === modal) {
                modal.style.display = 'none';
            }
        }
    </script>

    <!-- Modal CSS -->
    <style>
        #taskModal {
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0,0,0,0.5);
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .modal-content {
            background: white;
            padding: 30px;
            border-radius: 15px;
            max-width: 500px;
            width: 90%;
            box-shadow: 0 8px 32px rgba(0,0,0,0.2);
        }

        .modal-content h3 {
            margin-bottom: 20px;
            color: #333;
        }

        #quickActions {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
    </style>
</body>
</html>
""")

def main():
    """主函数"""
    print("🌐 Claude-Ollama Fusion Engine Dashboard")
    print("=" * 50)

    try:
        # 设置环境
        setup_dashboard()
        print("✅ Dashboard环境设置完成")

        # 创建引擎
        engine = create_engine()
        print(f"✅ Fusion Engine {engine.version} 已创建")

        # 创建应用
        app = DashboardApp(engine)
        print("✅ Dashboard应用已创建")

        # 启动服务
        print(f"\n🚀 启动Dashboard服务...")
        print(f"📍 访问地址: http://localhost:8080")
        print(f"⏹️  服务端口: 8080")
        print(f"🔧 引擎版本: {engine.version}")
        print(f"🕐 启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"\n按 Ctrl+C 停止服务\n")

        app.run(host='0.0.0.0', port=8080)

    except KeyboardInterrupt:
        print("\n👋 Dashboard服务已停止")
    except Exception as e:
        print(f"❌ 启动失败: {str(e)}")
        return 1

    return 0

if __name__ == "__main__":
    sys.exit(main())