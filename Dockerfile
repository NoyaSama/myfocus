# 1. 使用官方 Python 3.11 精简版作为基础镜像
FROM python:3.11-slim

# 2. 设置工作目录（容器里的项目文件夹）
WORKDIR /app

# 3. 复制依赖文件到容器里
COPY requirements.txt .

# 4. 安装依赖（使用清华镜像源加速，如果你在国内）
RUN pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 5. 复制项目所有文件到容器里
COPY . .

# 6. 声明容器会监听的端口
EXPOSE 5000

# 7. 容器启动时运行的命令
CMD ["python", "app.py"]