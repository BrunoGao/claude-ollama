#!/bin/bash
# 调试工具集 - Debug Tools

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 显示帮助信息
show_help() {
    cat << EOF
调试工具集 - Debug Tools

用法:
    debug-tools [命令] [参数]

命令:
    log         日志分析工具
    monitor     系统监控
    network     网络调试
    process     进程调试
    memory      内存分析
    performance 性能分析
    clean       清理工具

示例:
    debug-tools log app.log
    debug-tools monitor cpu
    debug-tools network 8080
    debug-tools process nginx
    debug-tools memory 1234
    debug-tools performance node
    debug-tools clean
EOF
}

# 日志分析
analyze_logs() {
    local log_file=$1
    if [ -z "$log_file" ]; then
        echo -e "${RED}❌ 请提供日志文件路径${NC}"
        return 1
    fi

    if [ ! -f "$log_file" ]; then
        echo -e "${RED}❌ 日志文件不存在: $log_file${NC}"
        return 1
    fi

    echo -e "${BLUE}📊 分析日志文件: $log_file${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    # 统计错误信息
    echo -e "${YELLOW}🔍 错误统计:${NC}"
    grep -i "error\|exception\|failed\|fatal" "$log_file" | wc -l | xargs echo "错误数量:"

    # 统计警告信息
    echo -e "${YELLOW}⚠️ 警告统计:${NC}"
    grep -i "warning\|warn" "$log_file" | wc -l | xargs echo "警告数量:"

    # 显示最近错误
    echo -e "${RED}❌ 最近错误 (前10条):${NC}"
    grep -i "error\|exception\|failed\|fatal" "$log_file" | tail -10 | head

    # 显示时间分布
    echo -e "${GREEN}📅 时间分布:${NC}"
    if grep -q "^\[" "$log_file"; then
        grep "^\[" "$log_file" | awk '{print $1}' | sort | uniq -c | sort -nr | head -5
    fi
}

# 系统监控
system_monitor() {
    local type=$1

    echo -e "${BLUE}🖥️ 系统监控${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    case $type in
        "cpu")
            echo -e "${YELLOW}💻 CPU使用率:${NC}"
            top -l 1 | head -10 | grep "CPU usage"
            ;;
        "memory")
            echo -e "${YELLOW}🧠 内存使用情况:${NC}"
            vm_stat | perl -ne '/page size of (\d+)/ and $ps=$1; /Pages\s+(.+):\s+(\d+)/ and printf("%-16s % 16.2f Mi\n", $1, $2 * $ps / (1024 * 1024))'
            ;;
        "disk")
            echo -e "${YELLOW}💾 磁盘使用情况:${NC}"
            df -h
            ;;
        "process")
            echo -e "${YELLOW}🔄 进程状态:${NC}"
            ps aux | head -10
            ;;
        *)
            echo -e "${GREEN}📊 完整系统状态:${NC}"
            echo "CPU: $(top -l 1 | grep "CPU usage" | awk '{print $3}' | sed 's/%//')"
            echo "内存: $(vm_stat | grep "Pages free" | awk '{print $3}' | sed 's/\.//')"
            echo "磁盘: $(df -h / | tail -1 | awk '{print $5}')"
            ;;
    esac
}

# 网络调试
network_debug() {
    local port=$1

    echo -e "${BLUE}🌐 网络调试${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    if [ -n "$port" ]; then
        echo -e "${YELLOW}🔍 检查端口 $port:${NC}"
        lsof -i :$port
        echo -e "${YELLOW}🔍 端口连通性测试:${NC}"
        nc -zv localhost $port
    else
        echo -e "${YELLOW}🌍 网络连接状态:${NC}"
        netstat -an | head -10

        echo -e "${YELLOW}🔍 活跃监听端口:${NC}"
        lsof -i | head -10

        echo -e "${YELLOW}📡 网络接口状态:${NC}"
        ifconfig | grep -E "inet|status"
    fi
}

# 进程调试
process_debug() {
    local process_name=$1

    echo -e "${BLUE}⚙️ 进程调试${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    if [ -n "$process_name" ]; then
        echo -e "${YELLOW}🔍 查找进程: $process_name${NC}"
        ps aux | grep -i "$process_name" | grep -v grep

        # 获取进程ID
        local pid=$(pgrep -f "$process_name" | head -1)
        if [ -n "$pid" ]; then
            echo -e "${YELLOW}📊 进程详情 (PID: $pid):${NC}"
            ps -p $pid -o pid,ppid,cmd,%cpu,%mem,stat

            echo -e "${YELLOW}📁 进程文件描述符:${NC}"
            lsof -p $pid | head -10

            echo -e "${YELLOW}🔗 进程网络连接:${NC}"
            lsof -p $pid -i
        fi
    else
        echo -e "${YELLOW}🏃 运行中的进程:${NC}"
        ps aux | head -15
    fi
}

# 内存分析
memory_analysis() {
    local pid=$1

    echo -e "${BLUE}🧠 内存分析${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    if [ -n "$pid" ]; then
        echo -e "${YELLOW}📊 进程内存使用 (PID: $pid):${NC}"
        ps -p $pid -o pid,rss,vsz,pmem,comm

        if command -v leaks >/dev/null 2>&1; then
            echo -e "${YELLOW}💧 内存泄漏检测:${NC}"
            leaks $pid 2>/dev/null | head -20
        fi
    else
        echo -e "${YELLOW}🧠 系统内存概览:${NC}"
        vm_stat | perl -ne '/page size of (\d+)/ and $ps=$1; /Pages\s+(.+):\s+(\d+)/ and printf("%-16s % 16.2f Mi\n", $1, $2 * $ps / (1024 * 1024))'

        echo -e "${YELLOW}🔝 内存占用排行:${NC}"
        ps aux | sort -rk 4,4 | head -10 | awk '{printf "%-10s %6s %6s %s\n", $1, $4"%", $3"%", $11}'
    fi
}

# 性能分析
performance_analysis() {
    local app_type=$1

    echo -e "${BLUE}🚀 性能分析${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    case $app_type in
        "node")
            echo -e "${YELLOW}🟢 Node.js性能分析:${NC}"
            if command -v node >/dev/null 2>&1; then
                echo "使用 --inspect 启动Node.js应用进行调试"
                echo "node --inspect-brk app.js"
            fi
            ;;
        "python")
            echo -e "${YELLOW}🐍 Python性能分析:${NC}"
            if command -v python3 >/dev/null 2>&1; then
                echo "使用 cProfile 进行性能分析"
                echo "python3 -m cProfile -s time script.py"
            fi
            ;;
        "web")
            echo -e "${YELLOW}🌐 Web应用性能:${NC}"
            echo "使用浏览器开发者工具进行性能分析"
            echo "F12 -> Performance Tab"
            ;;
        *)
            echo -e "${GREEN}📊 通用性能分析:${NC}"
            echo "CPU: $(top -l 1 | grep "CPU usage" | head -1)"
            echo "内存: $(free -h 2>/dev/null || vm_stat | head -5)"
            echo "磁盘I/O: $(iostat 2>/dev/null || echo 'iostat命令不可用')"
            ;;
    esac
}

# 清理工具
cleanup_tools() {
    echo -e "${BLUE}🧹 清理工具${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    echo -e "${YELLOW}🗑️ 清理临时文件:${NC}"
    find /tmp -name "*.tmp" -o -name "*.log" -type f -mtime +7 -exec rm -f {} \; 2>/dev/null

    echo -e "${YELLOW}🧽 清理日志文件:${NC}"
    find . -name "*.log" -size +100M -exec ls -lh {} \; 2>/dev/null

    echo -e "${YELLOW}🔄 重启常用服务 (如果需要):${NC}"
    echo "# 手动重启服务示例:"
    echo "brew services restart nginx"
    echo "brew services restart redis"
    echo "sudo systemctl restart nginx  # Linux"
}

# 主函数
main() {
    local command=$1
    local param=$2

    case $command in
        "log")
            analyze_logs "$param"
            ;;
        "monitor")
            system_monitor "$param"
            ;;
        "network")
            network_debug "$param"
            ;;
        "process")
            process_debug "$param"
            ;;
        "memory")
            memory_analysis "$param"
            ;;
        "performance")
            performance_analysis "$param"
            ;;
        "clean")
            cleanup_tools
            ;;
        *)
            show_help
            ;;
    esac
}

# 检查依赖
check_dependencies() {
    local missing_deps=()

    for cmd in grep awk sed head tail sort wc; do
        if ! command -v $cmd >/dev/null 2>&1; then
            missing_deps+=($cmd)
        fi
    done

    if [ ${#missing_deps[@]} -gt 0 ]; then
        echo -e "${RED}❌ 缺少依赖: ${missing_deps[*]}${NC}"
        exit 1
    fi
}

# 运行检查和主程序
check_dependencies
main "$@"