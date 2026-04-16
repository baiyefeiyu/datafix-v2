#!/bin/bash
# 停止北元化工物料相似度对比平台

echo "正在停止北元化工物料相似度对比平台..."

# 查找并终止streamlit进程
pids=$(pgrep -f "streamlit run")
if [ -n "$pids" ]; then
    kill -TERM $pids
    sleep 3
    # 确保进程完全终止
    pids=$(pgrep -f "streamlit run")
    if [ -n "$pids" ]; then
        kill -KILL $pids
    fi
    echo "服务已停止"
else
    echo "未找到运行中的服务"
fi

# 清理日志文件
rm -f app.log app_foreground.log

echo "停止操作完成"