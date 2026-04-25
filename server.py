import json
import mimetypes
import os
import shutil
import sys
from cgi import FieldStorage
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse


ROOT_DIR = Path(__file__).resolve().parent
DEFAULT_UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(DEFAULT_UPLOAD_DIR))).resolve()
INDEX_FILE = ROOT_DIR / "index.html"
HOST = "0.0.0.0"
PORT = int(os.getenv("PORT", "8000"))
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}


def ensure_upload_dir():
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def sanitize_filename(name: str) -> str:
    base_name = Path(name).name.strip().replace(" ", "_")
    safe = "".join(ch for ch in base_name if ch.isalnum() or ch in {"_", "-", ".", "(", ")"})
    if not safe:
        safe = "photo"
    stem = Path(safe).stem or "photo"
    suffix = Path(safe).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        suffix = ".jpg"
    return f"{stem}{suffix}"


def build_unique_path(filename: str) -> Path:
    candidate = UPLOAD_DIR / filename
    if not candidate.exists():
        return candidate

    stem = candidate.stem
    suffix = candidate.suffix
    counter = 1
    while True:
        next_candidate = UPLOAD_DIR / f"{stem}_{counter}{suffix}"
        if not next_candidate.exists():
            return next_candidate
        counter += 1


def iter_photos():
    if not UPLOAD_DIR.exists():
        return []

    items = []
    for file_path in UPLOAD_DIR.iterdir():
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue

        stat = file_path.stat()
        encoded_name = quote(file_path.name)
        items.append(
            {
                "filename": file_path.name,
                "display_name": file_path.name,
                "size": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                "view_url": f"/uploads/{encoded_name}",
                "download_url": f"/download/{encoded_name}",
            }
        )
    return sorted(items, key=lambda item: item["modified_at"], reverse=True)


class PhotoHandler(BaseHTTPRequestHandler):
    server_version = "MeetingPhotoServer/1.0"

    def do_GET(self):
        self.handle_request(send_body=True)

    def do_HEAD(self):
        self.handle_request(send_body=False)

    def handle_request(self, send_body: bool):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            self.serve_file(INDEX_FILE, content_type="text/html; charset=utf-8", send_body=send_body)
            return

        if path == "/api/photos":
            photos = iter_photos()
            self.send_json(photos, status=HTTPStatus.OK, send_body=send_body)
            return

        if path.startswith("/uploads/"):
            filename = unquote(path.removeprefix("/uploads/"))
            self.serve_uploaded_file(filename, as_attachment=False, send_body=send_body)
            return

        if path.startswith("/download/"):
            filename = unquote(path.removeprefix("/download/"))
            self.serve_uploaded_file(filename, as_attachment=True, send_body=send_body)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "页面不存在")

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/upload":
            self.send_error(HTTPStatus.NOT_FOUND, "接口不存在")
            return

        ensure_upload_dir()
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self.send_json({"message": "请使用表单上传文件。"}, status=HTTPStatus.BAD_REQUEST)
            return

        form = FieldStorage(
            fp=self.rfile,
            headers=self.headers,
            environ={
                "REQUEST_METHOD": "POST",
                "CONTENT_TYPE": content_type,
            },
        )

        if "photos" not in form:
            self.send_json({"message": "没有接收到照片文件。"}, status=HTTPStatus.BAD_REQUEST)
            return

        uploaded_items = form["photos"]
        if not isinstance(uploaded_items, list):
            uploaded_items = [uploaded_items]

        saved = []
        for item in uploaded_items:
            if not getattr(item, "filename", None):
                continue
            original_name = sanitize_filename(item.filename)
            target_path = build_unique_path(original_name)
            with target_path.open("wb") as output_file:
                shutil.copyfileobj(item.file, output_file)
            saved.append(target_path.name)

        if not saved:
            self.send_json({"message": "没有可保存的照片文件。"}, status=HTTPStatus.BAD_REQUEST)
            return

        message = f"上传成功，共保存 {len(saved)} 张照片。"
        self.send_json({"message": message, "files": saved}, status=HTTPStatus.OK)

    def serve_uploaded_file(self, filename: str, as_attachment: bool, send_body: bool):
        safe_name = Path(filename).name
        file_path = UPLOAD_DIR / safe_name
        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "照片不存在")
            return

        content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        self.serve_file(
            file_path,
            content_type=content_type,
            as_attachment=as_attachment,
            send_body=send_body,
        )

    def serve_file(
        self,
        file_path: Path,
        content_type: str,
        as_attachment: bool = False,
        send_body: bool = True,
    ):
        if not file_path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "文件不存在")
            return

        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if as_attachment:
            encoded_name = quote(file_path.name)
            self.send_header(
                "Content-Disposition",
                f"attachment; filename*=UTF-8''{encoded_name}",
            )
        self.end_headers()
        if send_body:
            self.wfile.write(data)

    def send_json(self, payload, status=HTTPStatus.OK, send_body: bool = True):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def log_message(self, format, *args):
        sys.stdout.write("%s - - [%s] %s\n" % (self.client_address[0], self.log_date_time_string(), format % args))


def main():
    ensure_upload_dir()
    server = ThreadingHTTPServer((HOST, PORT), PhotoHandler)
    print(f"会议照片页面已启动：http://127.0.0.1:{PORT}")
    print(f"照片保存目录：{UPLOAD_DIR}")
    print("如需局域网访问，请将本机 IP 和端口发给专家。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
