# app/controllers/auth.py

from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import jwt
import datetime
import os
from app.services.mongo_service import mongo_collections

# Tạo Blueprint (Tương đương [ApiController] [Route("api/auth")])
auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

# Lấy cấu hình JWT từ biến môi trường
JWT_KEY = os.getenv("JWT_KEY")
JWT_ISSUER = os.getenv("JWT_ISSUER")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE")
try:
    # Lấy thời gian hết hạn từ biến môi trường
    GLOBAL_JWT_EXPIRES_MINUTES = int(os.getenv("JWT_EXPIRES_MINUTES", 120))
except (ValueError, TypeError):
    GLOBAL_JWT_EXPIRES_MINUTES = 120

if not JWT_KEY:
    raise ValueError("JWT_KEY chưa được cấu hình!")


def generate_jwt(user_id, username, expires_minutes): 
    """Tạo JWT token, tương đương GenerateJwt(User u).
    Sử dụng datetime aware cho exp/iat để tránh lệch múi giờ dẫn đến ExpiredSignatureError."""

    now_utc = datetime.datetime.utcnow()
    expires = now_utc + datetime.timedelta(minutes=expires_minutes)

    payload = {
        'sub': str(user_id),
        'unique_name': username,
        'exp': expires,              # datetime trực tiếp, PyJWT sẽ xử lý đúng
        'iat': now_utc,
    }
    # Chỉ thêm iss/aud nếu có cấu hình
    if JWT_ISSUER:
        payload['iss'] = JWT_ISSUER
    if JWT_AUDIENCE:
        payload['aud'] = JWT_AUDIENCE

    token = jwt.encode(payload, JWT_KEY, algorithm='HS256')
    return token


@auth_bp.route('/register', methods=['POST'])
def register():
    """
    Endpoint Đăng ký người dùng mới.
    ---
    tags:
      - Authentication
    parameters:
      - name: body
        in: body
        required: true
        schema:
          id: Register
          required:
            - username
            - password
            - fullName
          properties:
            username:
              type: string
              description: Email dùng làm username.
            password:
              type: string
              description: Mật khẩu.
            fullName:
              type: string
              description: Họ và tên người dùng.
    responses:
      200:
        description: Đăng ký thành công và trả về thông tin người dùng.
        schema:
          properties:
            id:
              type: string
              description: MongoDB ObjectId của người dùng.
            username:
              type: string
            fullName:
              type: string
      400:
        description: Thiếu username, password hoặc fullName.
      409:
        description: Username đã tồn tại.
    """
    data = request.get_json() 
    username = data.get('username')
    password = data.get('password')
    full_name = data.get('fullName')

    if not username or not password or not full_name or not username.strip() or not password.strip() or not full_name.strip():
        return jsonify({"error": "Thiếu username/password/full name."}), 400 # BadRequest

    user_doc = mongo_collections.users.find_one({"username": username.strip()})
    if user_doc:
        return jsonify({"error": "Username đã tồn tại."}), 409 # Conflict

    password_hash = generate_password_hash(password.strip(), method='pbkdf2:sha256', salt_length=16) 

    # Luôn đặt role mặc định là 'user' khi đăng ký
    user = {
        "username": username.strip(),
        "passwordHash": password_hash,
        "fullName": full_name.strip(),
        "role": "user",
        "status": "active",
        "points": 0,
        "createdAt": datetime.datetime.utcnow(),
        "updatedAt": datetime.datetime.utcnow()
    }
    
    result = mongo_collections.users.insert_one(user)
    
    return jsonify({
        "id": str(result.inserted_id),
        "username": user["username"],
        "fullName": user["fullName"]
    }), 200 # Ok


@auth_bp.route('/login', methods=['POST'])
def login():
    """
    Endpoint Đăng nhập người dùng và trả về JWT token.
    ---
    tags:
      - Authentication
    parameters:
      - name: body
        in: body
        required: true
        schema:
          id: Login
          required:
            - username
            - password
          properties:
            username:
              type: string
              description: Email/Username.
            password:
              type: string
              description: Mật khẩu.
    responses:
      200:
        description: Đăng nhập thành công và trả về token.
        schema:
          properties:
            token:
              type: string
              description: JSON Web Token (JWT).
            user:
              type: object
              properties:
                id:
                  type: string
                username:
                  type: string
      401:
        description: Sai username hoặc mật khẩu.
    """
    data = request.get_json() 
    username = data.get('username')
    password = data.get('password')

    user_doc = mongo_collections.users.find_one({"username": username})
    
    if not user_doc:
        return jsonify({"error": "Sai username hoặc mật khẩu."}), 401 # Unauthorized
    
    # Kiểm tra status của user
    user_status = user_doc.get("status", "active")
    if user_status == "locked":
        return jsonify({
            "error": "Tài khoản của bạn đã bị khóa. Vui lòng liên hệ đến email toivaem136317@gmail.com để được hỗ trợ."
        }), 403 # Forbidden
    
    if check_password_hash(user_doc["passwordHash"], password):
        user_id = user_doc["_id"]
        
        token = generate_jwt(user_id, user_doc["username"], GLOBAL_JWT_EXPIRES_MINUTES)
        
        return jsonify({
            "token": token,
            "user": {
                "id": str(user_id),
                "username": user_doc["username"],
                "fullName": user_doc.get("fullName", None),
                "role": user_doc.get("role", "user"),
                "status": user_doc.get("status", "active")
            }
        }), 200 # Ok
    else:
        return jsonify({"error": "Sai username hoặc mật khẩu."}), 401 # Unauthorized