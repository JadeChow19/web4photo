# 会议照片上传与下载页面

这是一个支持公网部署的会议照片页面，适合用于：

- 现场工作人员上传当天会议照片
- 专家通过公开链接在线查看和下载照片
- 会后继续保留资料，不依赖本地电脑一直开着

## 已支持的能力

- 多张照片上传
- 在线预览
- 单张原图下载
- 兼容云端 `PORT` 环境变量
- 兼容独立持久化存储目录 `UPLOAD_DIR`
- 已附带 Render 部署文件 `render.yaml`

## 本地启动

在当前目录执行：

```bash
python3 server.py
```

本机访问：

```text
http://127.0.0.1:8000/
```

## Render 公网部署

这个项目已经按 Render Web Service 方式准备好了，部署后会得到一个公网链接，通常形如：

```text
https://你的服务名.onrender.com
```

### 部署步骤

1. 把当前项目上传到 GitHub 仓库
2. 登录 Render
3. 选择 `New +` -> `Blueprint`
4. 连接刚刚的 GitHub 仓库
5. Render 会自动识别根目录下的 `render.yaml`
6. 确认创建服务后开始部署
7. 部署完成后，Render 会生成公网访问链接

### 当前部署配置

- 服务类型：Python Web Service
- 启动命令：`python3 server.py`
- 构建命令：`pip install -r requirements.txt`
- 存储方式：挂载持久化磁盘到 `/var/data/meeting-photos`
- 上传目录环境变量：`UPLOAD_DIR=/var/data/meeting-photos`

### 为什么要挂载磁盘

如果没有持久化磁盘，用户上传的会议照片可能会在服务重启或重新部署后丢失。
当前配置已经按“正式分享页面”的需求，使用独立磁盘保存照片。

## 自定义正式域名

如果你们后续有自己的域名，比如：

```text
photos.example.com
```

可以在 Render 部署完成后，把自定义域名绑定到这个服务上，这样专家拿到的就是正式域名链接，而不是默认的 `onrender.com` 链接。

## 文件说明

- `index.html`：前端页面
- `server.py`：上传、列表、下载服务
- `render.yaml`：Render 部署配置
- `requirements.txt`：部署依赖
- `uploads/`：本地开发时的照片目录

## 备注

这个仓库现在已经是“可部署到公网”的版本。
如果你希望，我下一步可以继续帮你补两项内容：

1. 生成适合直接上传到 GitHub 的仓库结构
2. 改成带你们单位名称和 Logo 的正式页面
