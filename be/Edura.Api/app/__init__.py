# app/__init__.py
from flask import Flask, jsonify
from dotenv import load_dotenv
import os
from flasgger import Swagger
from flask_cors import CORS
from flask_socketio import SocketIO

socketio = SocketIO(cors_allowed_origins="*")


def create_app():
    # Load biến môi trường từ .env
    load_dotenv()

    app = Flask(__name__)

    # --- JWT settings để controllers cùng lấy 1 chỗ ---
    app.config["JWT_KEY"] = os.getenv("JWT_KEY")
    app.config["JWT_ISSUER"] = os.getenv("JWT_ISSUER")
    app.config["JWT_AUDIENCE"] = os.getenv("JWT_AUDIENCE")

    # --- Cấu hình cơ bản ---
    app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "default_secret_key")
    # Giới hạn dung lượng upload (100MB) – đồng bộ với hạn mức xử lý PDF/S3
    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

    # --- CORS ---
    # Dev: mở tất cả. Khi deploy, chỉ định domain FE (ví dụ http://localhost:5173)
    CORS(
        app,
        resources={r"/api/*": {"origins": "*"}},
        supports_credentials=False,
        allow_headers=["Content-Type", "Authorization"],
        expose_headers=["Authorization"],
    )

    # --- Swagger ---
    swagger_template = {
        "swagger": "2.0",
        "info": {
            "title": "Edura API",
            "description": "API cho upload tài liệu (S3) và metadata (Mongo) + Lookups",
            "version": "1.0.0",
        },
        "basePath": "/",
        "schemes": ["http", "https"],
        "securityDefinitions": {
            "Bearer": {
                "type": "apiKey",
                "name": "Authorization",
                "in": "header",
                "description": "Ví dụ: Bearer <token>",
            }
        },
    }
    Swagger(app, template=swagger_template)

    # --- Đăng ký Blueprints (Controllers) ---
    # Import bên trong để tránh circular imports
    from app.controllers.auth import auth_bp
    from app.controllers.documents import documents_bp
    from app.controllers.lookups import lookups_bp
    from app.controllers.search import search_bp
    from app.controllers.admin import admin_bp
    from app.controllers.quizzes import quizzes_bp
    from app.controllers.profile import profile_bp
    from app.controllers.chat import chat_bp

    app.register_blueprint(quizzes_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(lookups_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(chat_bp)

    # --- Error handlers gọn ---
    @app.errorhandler(413)
    def payload_too_large(e):
        return jsonify({"error": "File quá lớn. Giới hạn 100MB."}), 413

    @app.errorhandler(Exception)
    def handle_unexpected(e):
        # Tránh lộ stacktrace ở prod; nếu cần log chi tiết thì dùng logger/Sentry
        return jsonify({"error": "Lỗi hệ thống", "detail": str(e)}), 500

    socketio.init_app(app, cors_allowed_origins="*")

    # Đăng ký Socket.IO handlers
    from app import socket_events  # noqa: F401

    return app
