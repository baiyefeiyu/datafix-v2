#!/usr/bin/env python3
"""简单的网络测试页面，用于排查局域网访问问题"""

from http.server import HTTPServer, SimpleHTTPRequestHandler
import socket
import sys
import os

class TestHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            html = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>网络测试</title>
<style>
body { font-family: sans-serif; max-width: 600px; margin: 50px auto; padding: 20px; }
h1 { color: #333; }
.ok { color: green; font-size: 1.2em; }
.box { background: #f0f0f0; padding: 15px; border-radius: 8px; margin: 10px 0; }
</style></head>
<body>
<h1>网络连通性测试</h1>
<div class="box">
<p class="ok">✅ 如果你能看到这个页面，说明：</p>
<ul>
<li>服务器 Python 进程正常运行</li>
<li>端口绑定成功</li>
<li>局域网网络连通（防火墙已放行）</li>
</ul>
</div>
<div class="box">
<p>如果看不到，请检查：</p>
<ul>
<li>防火墙是否放行了端口（<code>sudo ufw status</code>）</li>
<li>服务是否绑定到 <code>0.0.0.0</code> 而非 <code>127.0.0.1</code></li>
<li>客户端和服务器是否在同一网段</li>
</ul>
</div>
</body></html>"""
            self.wfile.write(html.encode('utf-8'))
        else:
            super().do_GET()

def get_local_ip():
    """获取本机局域网IP"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

if __name__ == '__main__':
    port = 8899
    ip = get_local_ip()

    # 检查端口占用
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(('0.0.0.0', port)) == 0:
            print(f"端口 {port} 已被占用，尝试其他端口...")
            port = 8898

    print(f"测试服务器启动在 http://0.0.0.0:{port}")
    print(f"本机局域网IP: {ip}")
    print(f"请从其他设备访问: http://{ip}:{port}")
    print("按 Ctrl+C 停止")

    server = HTTPServer(('0.0.0.0', port), TestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
        server.server_close()
