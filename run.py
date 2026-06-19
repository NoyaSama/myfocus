import sys
import os
import threading
import webview
from app import app, init_db

def start_flask():
    """在后台线程启动 Flask"""
    init_db()
    app.run(host='127.0.0.1', port=5000, debug=False)

if __name__ == '__main__':
    # 启动 Flask 后台线程
    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()
    
    # 创建原生窗口，嵌入网页
    webview.create_window(
        title='MyFocus - 任务看板',
        url='http://127.0.0.1:5000',
        width=1000,
        height=700,
        min_size=(600, 400),
        resizable=True,
        fullscreen=False
    )
    
    webview.start()