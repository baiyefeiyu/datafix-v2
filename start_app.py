#!/usr/bin/env python3
"""
北元化工物料相似度对比平台
现代化界面版本
"""

import subprocess
import sys
import os

def main():
    print("🚀 启动北元化工物料相似度对比平台...")
    print("等待应用启动，请访问 http://localhost:8506 查看界面")

    # 获取当前目录
    current_dir = os.path.dirname(os.path.abspath(__file__))
    main_py_path = os.path.join(current_dir, "src", "main.py")

    if not os.path.exists(main_py_path):
        print(f"错误: 未找到主程序文件 {main_py_path}")
        sys.exit(1)

    # 启动Streamlit应用
    cmd = [
        sys.executable, "-m", "streamlit", "run",
        main_py_path,
        "--server.address=localhost",
        "--server.port=8506"
    ]

    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"启动应用时出错: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 应用已停止")
        sys.exit(0)

if __name__ == "__main__":
    main()