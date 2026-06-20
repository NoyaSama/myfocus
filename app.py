# ==================== 导入依赖 ====================
import sqlite3                                          # Python 内置的轻量级数据库
from flask import (                                      # Flask 框架的核心组件
    Flask,                                              # 创建 Web 应用
    render_template,                                    # 返回 HTML 页面
    request,                                            # 读取前端发送的数据
    jsonify,                                            # 将 Python 数据转为 JSON 返回
    session,                                            # 保持用户登录状态
    redirect,                                           # 重定向到其他页面
    url_for,                                            # 根据函数名生成 URL
    send_from_directory                                 # 发送静态文件
)
from flask_bcrypt import Bcrypt                         # 密码哈希加密
from functools import wraps                             # 装饰器工具

# ==================== 初始化应用 ====================
app = Flask(__name__)                                   # 创建 Flask 应用实例（必须最先）
app.secret_key = 'your-secret-key-change-me'            # 加密 session 的密钥
bcrypt = Bcrypt(app)                                    # 初始化密码加密工具

# ==================== Service Worker 路由 ====================
@app.route('/sw.js')
def service_worker():
    """提供 Service Worker 文件（PWA 离线缓存用）"""
    return send_from_directory('static', 'sw.js')

@app.route('/pomo')
def pomo():
    return render_template('pomo.html')


# ==================== 数据库初始化 ====================
def init_db():
    """
    在应用启动时调用，确保需要的表都存在。
    如果表不存在就创建，存在就跳过。
    """
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()

    # 创建用户表
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    )''')

    # 创建任务表
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        content TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'todo',
        user_id INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )''')

    conn.commit()
    conn.close()


# ==================== 登录验证装饰器 ====================
def login_required(f):
    """检查用户是否已登录，未登录则跳转登录页"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated_function


# ==================== 页面路由 ====================

@app.route('/')
@login_required
def index():
    """任务看板主页"""
    return render_template('index.html')


@app.route('/login')
def login_page():
    """登录页面"""
    return render_template('login.html')


@app.route('/register')
def register_page():
    """注册页面"""
    return render_template('register.html')

@app.route('/game')
def game():
    """Flappy Bird 游戏"""
    return render_template('game.html')

# ==================== API：用户注册 ====================

@app.route('/api/register', methods=['POST'])
def register():
    """注册新用户，密码用 bcrypt 加密存储"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        return jsonify({'error': '用户名和密码不能为空'}), 400
    if len(username) < 2:
        return jsonify({'error': '用户名至少2个字符'}), 400
    if len(password) < 4:
        return jsonify({'error': '密码至少4个字符'}), 400

    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()

    c.execute('SELECT id FROM users WHERE username = ?', (username,))
    if c.fetchone():
        conn.close()
        return jsonify({'error': '用户名已存在'}), 409

    password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
    c.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)',
              (username, password_hash))
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': '注册成功'}), 201


# ==================== API：用户登录 ====================

@app.route('/api/login', methods=['POST'])
def login():
    """用户登录，验证成功后把用户信息存入 session"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('SELECT id, password_hash FROM users WHERE username = ?', (username,))
    user = c.fetchone()
    conn.close()

    if user and bcrypt.check_password_hash(user[1], password):
        session['user_id'] = user[0]
        session['username'] = username
        return jsonify({'success': True, 'message': '登录成功'})

    return jsonify({'error': '用户名或密码错误'}), 401


# ==================== API：登出 ====================

@app.route('/api/logout', methods=['POST'])
def logout():
    """清除 session，退出登录"""
    session.clear()
    return jsonify({'success': True})


# ==================== API：获取当前用户信息 ====================

@app.route('/api/me')
@login_required
def get_me():
    """返回当前登录用户的用户名"""
    return jsonify({'username': session.get('username')})


# ==================== API：获取任务列表 ====================

@app.route('/api/tasks')
@login_required
def get_tasks():
    """获取当前用户的所有任务"""
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('SELECT id, content, status FROM tasks WHERE user_id = ?',
              (session['user_id'],))
    tasks = [{'id': r[0], 'content': r[1], 'status': r[2]} for r in c.fetchall()]
    conn.close()
    return jsonify(tasks)


# ==================== API：新增任务 ====================

@app.route('/api/tasks', methods=['POST'])
@login_required
def add_task():
    """添加新任务，自动关联当前用户"""
    data = request.get_json()
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('INSERT INTO tasks (content, user_id) VALUES (?, ?)',
              (data['content'], session['user_id']))
    conn.commit()
    new_id = c.lastrowid
    conn.close()
    return jsonify({'id': new_id, 'content': data['content'], 'status': 'todo'}), 201


# ==================== API：更新任务状态 ====================

@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
@login_required
def update_task(task_id):
    """更新任务状态，同时验证任务属于当前用户"""
    data = request.get_json()
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('UPDATE tasks SET status = ? WHERE id = ? AND user_id = ?',
              (data['status'], task_id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


# ==================== API：编辑任务内容 ====================

@app.route('/api/tasks/<int:task_id>/content', methods=['PUT'])
@login_required
def edit_task_content(task_id):
    """修改任务文字内容"""
    data = request.get_json()
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('UPDATE tasks SET content = ? WHERE id = ? AND user_id = ?',
              (data['content'], task_id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


# ==================== API：删除任务 ====================

@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
@login_required
def delete_task(task_id):
    """删除任务，同时验证任务属于当前用户"""
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('DELETE FROM tasks WHERE id = ? AND user_id = ?',
              (task_id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


# ==================== 应用启动 ====================

if __name__ == '__main__':
    init_db()
    # 直接运行时启动 Flask（用于开发调试）
    app.run(debug=True, host='0.0.0.0')