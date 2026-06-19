# ==================== 导入依赖 ====================
import sqlite3                                          # Python 内置的轻量级数据库
from flask import (                                      # Flask 框架的核心组件
    Flask,                                              # 创建 Web 应用
    render_template,                                    # 返回 HTML 页面
    request,                                            # 读取前端发送的数据
    jsonify,                                            # 将 Python 数据转为 JSON 返回
    session,                                            # 保持用户登录状态（类似浏览器的临时身份证）
    redirect,                                           # 重定向到其他页面
    url_for                                             # 根据函数名生成 URL
)
from flask_bcrypt import Bcrypt                         # 密码哈希加密，不存明文
from functools import wraps                             # 装饰器工具，用于保护路由

# ==================== 初始化应用 ====================
app = Flask(__name__)                                   # 创建 Flask 应用实例
app.secret_key = 'your-secret-key-change-me'            # 用于加密 session 的密钥
                                                        # 生产环境要改成随机字符串
bcrypt = Bcrypt(app)                                    # 初始化密码加密工具


# ==================== 数据库初始化 ====================
def init_db():
    """
    在应用启动时调用，确保需要的表都存在。
    如果表不存在就创建，存在就跳过（IF NOT EXISTS）。
    """
    conn = sqlite3.connect('tasks.db')                  # 连接数据库文件（不存在则自动创建）
    c = conn.cursor()                                    # 获取游标，用来执行 SQL

    # 创建用户表
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    )''')

    # 创建任务表（比之前多了 user_id 外键）
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        content TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'todo',
        user_id INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )''')

    conn.commit()                                        # 提交更改
    conn.close()                                         # 关闭连接

# ==================== 登录验证装饰器 ====================
def login_required(f):
    """
    装饰器：检查用户是否已登录。
    如果 session 中没有 user_id，就重定向到登录页。
    放在任何需要登录才能访问的路由上面。
    """
    @wraps(f)                                            # 保留原函数的名称和文档
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:                     # 检查是否登录
            return redirect(url_for('login_page'))       # 没登录就跳转登录页
        return f(*args, **kwargs)                        # 已登录就正常执行
    return decorated_function


# ==================== 页面路由 ====================

@app.route('/')
@login_required                                          # 需要登录才能访问首页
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


# ==================== API：用户注册 ====================

@app.route('/api/register', methods=['POST'])
def register():
    """
    注册新用户。
    接收 JSON：{"username": "xxx", "password": "xxx"}
    密码用 bcrypt 加密后存储，不存明文。
    """
    data = request.get_json()                            # 获取前端发来的 JSON 数据
    username = data.get('username', '').strip()          # 取出用户名并去除首尾空格
    password = data.get('password', '').strip()          # 取出密码

    # --- 输入验证 ---
    if not username or not password:
        return jsonify({'error': '用户名和密码不能为空'}), 400
    if len(username) < 2:
        return jsonify({'error': '用户名至少2个字符'}), 400
    if len(password) < 4:
        return jsonify({'error': '密码至少4个字符'}), 400

    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()

    # 检查用户名是否已存在
    c.execute('SELECT id FROM users WHERE username = ?', (username,))
    if c.fetchone():                                     # 如果查询到了结果，说明用户名被占用
        conn.close()
        return jsonify({'error': '用户名已存在'}), 409   # 409 Conflict

    # 密码加密存储
    # generate_password_hash 会把 "123456" 变成类似 "$2b$12$xxxx" 的哈希值
    password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
    c.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)',
              (username, password_hash))
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': '注册成功'}), 201


# ==================== API：用户登录 ====================

@app.route('/api/login', methods=['POST'])
def login():
    """
    用户登录。
    接收 JSON：{"username": "xxx", "password": "xxx"}
    验证成功后，把用户 ID 和用户名存入 session。
    """
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    # 根据用户名查找用户
    c.execute('SELECT id, password_hash FROM users WHERE username = ?', (username,))
    user = c.fetchone()
    conn.close()

    # user 是一个元组：(id, password_hash)，如果没找到则是 None
    # check_password_hash 对比输入的密码和数据库中的哈希是否匹配
    if user and bcrypt.check_password_hash(user[1], password):
        session['user_id'] = user[0]                     # 把用户 ID 存到 session
        session['username'] = username                   # 把用户名也存进去
        return jsonify({'success': True, 'message': '登录成功'})

    # 用户名不存在或密码错误
    return jsonify({'error': '用户名或密码错误'}), 401   # 401 Unauthorized


# ==================== API：登出 ====================

@app.route('/api/logout', methods=['POST'])
def logout():
    """清除 session，退出登录"""
    session.clear()                                      # 清空所有 session 数据
    return jsonify({'success': True})


# ==================== API：获取当前用户信息 ====================

@app.route('/api/me')
@login_required
def get_me():
    """返回当前登录用户的用户名（用于页面顶部显示）"""
    return jsonify({'username': session.get('username')})


# ==================== API：获取任务列表 ====================

@app.route('/api/tasks')
@login_required                                          # 必须登录
def get_tasks():
    """
    获取当前用户的所有任务。
    注意 WHERE user_id = ? 只会查当前用户的数据。
    这样 A 用户看不到 B 用户的任务。
    """
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    # 关键：只查当前用户的任务
    c.execute('SELECT id, content, status FROM tasks WHERE user_id = ?',
              (session['user_id'],))
    # 把查询结果转成字典列表
    tasks = [{'id': r[0], 'content': r[1], 'status': r[2]} for r in c.fetchall()]
    conn.close()
    return jsonify(tasks)


# ==================== API：新增任务 ====================

@app.route('/api/tasks', methods=['POST'])
@login_required
def add_task():
    """
    添加新任务。
    任务会自动关联到当前用户（user_id = session['user_id']）。
    """
    data = request.get_json()
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    # 插入时带上 user_id
    c.execute('INSERT INTO tasks (content, user_id) VALUES (?, ?)',
              (data['content'], session['user_id']))
    conn.commit()
    new_id = c.lastrowid                             # 获取自动生成的 ID
    conn.close()
    return jsonify({'id': new_id, 'content': data['content'], 'status': 'todo'}), 201


# ==================== API：更新任务状态（拖拽用） ====================

@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
@login_required
def update_task(task_id):
    """
    更新任务状态（todo/doing/done）。
    WHERE 条件同时检查 id 和 user_id，防止用户修改别人的任务。
    """
    data = request.get_json()
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    # 只更新属于当前用户且 ID 匹配的任务
    c.execute('UPDATE tasks SET status = ? WHERE id = ? AND user_id = ?',
              (data['status'], task_id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


# ==================== API：编辑任务内容 ====================

@app.route('/api/tasks/<int:task_id>/content', methods=['PUT'])
@login_required
def edit_task_content(task_id):
    """
    修改任务文字内容。
    同样验证任务属于当前用户。
    """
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
    """
    删除任务。
    同时验证任务属于当前用户，不能删除别人的任务。
    """
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('DELETE FROM tasks WHERE id = ? AND user_id = ?',
              (task_id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


# ==================== 应用启动 ====================

if __name__ == '__main__':
    init_db()                                            # 启动时初始化数据库
    app.run(debug=True, host='0.0.0.0')                 # 启动服务器