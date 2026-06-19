import sqlite3
from flask import Flask, render_template, request, jsonify

# import sqlite3：这是 Python 自带的轻量级数据库，我们的任务数据就存在这里。不需要额外安装。
# from flask import Flask, ...：从之前安装的 flask 库里，引入四个工具：
# Flask：创建网站应用的核心。
# render_template：用来返回 HTML 页面。
# request：用来读取前端发来的数据。
# jsonify：把 Python 的列表或字典自动转成 JSON 格式返回给前端。

app = Flask(__name__) # 创建了一个 Flask 应用对象，我们把它赋值给变量 app
# __name__ 是一个 Python 内置变量，代表当前模块的名字

#初始化数据库
def init_db(): #定义一个名为 init_db 的函数，专门负责初始化数据库
    conn = sqlite3.connect('tasks.db') #连接到一个名为 tasks.db 的文件。如果文件不存在，它会自动创建。
    c = conn.cursor() #获取一个“游标”
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        content TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'todo'
    )''') #执行一条 SQL 语句，创建一张名为 tasks 的表
#id：整型，主键，自动递增。每条任务都有唯一编号。
#content：文本类型，不能为空。存任务的具体内容。
#status：文本类型，不能为空，默认值为 'todo'。存任务的状态（todo/doing/done）。
#IF NOT EXISTS 的意思是：如果表已经存在，就跳过，不会重复创建或报错。

    conn.commit() #提交更改，确认写入
    conn.close() #关闭数据库连接

# 页面路由
@app.route('/') #这是一个“装饰器”，告诉 Flask：“当有人访问网站根目录（也就是 http://127.0.0.1:5000/）的时候，执行下面这个函数。”
def index():
    return render_template('index.html') #去 templates 文件夹里找到 index.html 这个文件，把它渲染成网页返回给浏览器

# API-获取所有任务
@app.route('/api/tasks') #访问地址是 /api/tasks，这会返回数据而不是页面，所以叫 API
def get_tasks():
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('SELECT id, content, status FROM tasks') #查询 tasks 表里的所有行，取三列
    tasks = [{'id': r[0], 'content': r[1], 'status': r[2]} for r in c.fetchall()] 
    conn.close()
    return jsonify(tasks)

# API-新增任务
@app.route('/api/tasks', methods=['POST']) #声明这个路由只接受 POST 请求（通常用于发送数据）
def add_task():
    data = request.get_json() #读取前端通过 POST 发来的 JSON 数据，解析成 Python 字典。比如前端发 {"content": "新任务"}，这里 data 就是那个字典
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('INSERT INTO tasks (content) VALUES (?)', (data['content'],)) #插入一行新数据，只填入 content 列。用 ? 占位符是为了防止 SQL 注入攻击，Flask 会自动把 (data['content'],) 这个元组里的值安全地填进去。
    conn.commit() #提交
    new_id = c.lastrowid # 拿到刚才插入的那条记录自动生成的 id
    conn.close()
    return jsonify({'id': new_id, 'content': data['content'], 'status': 'todo'}), 201 #把新任务的信息原样返回，并带上 HTTP 状态码 201，代表“创建成功”。

# API-更新任务状态（拖拽用）
@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    data = request.get_json()
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('UPDATE tasks SET status = ? WHERE id = ?', (data['status'], task_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

"""解释：
<int:task_id>：URL 里包含一个整数变量。比如访问 /api/tasks/3，task_id 就会是 3。
methods=['PUT']：PUT 请求通常用于更新数据。
c.execute('UPDATE tasks SET status = ? WHERE id = ?', (data['status'], task_id))：
把指定 id 的任务的 status 改成前端发来的新状态。
两个 ? 分别对应 (data['status'], task_id) 这个元组里的两个值。"""

# ---- API：编辑任务内容 ----
@app.route('/api/tasks/<int:task_id>/content', methods=['PUT'])
def edit_task_content(task_id):
    data = request.get_json()
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('UPDATE tasks SET content = ? WHERE id = ?', (data['content'], task_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

"""解释：

URL 是 /api/tasks/数字/content，和更新状态的 URL 区分开，语义更清晰。

从请求体里拿到新的 content，更新对应 id 的行。

记得保存文件。"""

# API - 删除任务
@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    conn = sqlite3.connect('tasks.db')
    c = conn.cursor()
    c.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})
"""解释：

methods=['DELETE']：DELETE 请求用于删除。

c.execute('DELETE FROM tasks WHERE id = ?', (task_id,))：删除指定 id 的行。

注意这里没用到 request.get_json()，因为任务 id 已经在 URL 里了，不需要额外发数据。"""

# 启动应用
if __name__ == '__main__':
    init_db()
    app.run(debug=False, host='0.0.0.0')

"""解释：

if __name__ == '__main__':：这是个判断。
当你直接用 python app.py 命令运行这个文件时，条件成立，里面的代码会执行。
如果这个文件是被别的文件引入的，条件就不成立。这是 Python 的常见写法。

init_db()：启动时先初始化数据库，确保表存在。

app.run(debug=True)：启动 Flask 开发服务器。debug=True 有两个好处：

你修改代码保存后，服务器会自动重启，不用手动重启。
如果程序报错，网页上会显示详细的错误信息，方便调试。"""

