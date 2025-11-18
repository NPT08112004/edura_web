from flask import Blueprint, jsonify, request
from app.services.mongo_service import mongo_collections
from pymongo.errors import DuplicateKeyError

lookups_bp = Blueprint('lookups', __name__, url_prefix='/api/lookups')

@lookups_bp.route('/schools', methods=['GET'])
def get_schools():
    schools = list(mongo_collections.schools.find({}, {"name": 1}))
    return jsonify([{"_id": str(s["_id"]), "name": s["name"]} for s in schools])

@lookups_bp.route('/categories', methods=['GET'])
def get_categories():
    cats = list(mongo_collections.categories.find({}, {"name": 1}))
    return jsonify([{"_id": str(c["_id"]), "name": c["name"]} for c in cats])

@lookups_bp.route('/seed', methods=['POST'])
def seed():
    payload = request.get_json(silent=True) or {}
    default_schools = payload.get("schools") or [
        "ĐH Bách Khoa TP.HCM", "ĐH Khoa học Tự nhiên TP.HCM", "ĐH CNTT (UIT)",
        "ĐH Kinh Tế TP.HCM", "ĐH Sư Phạm Kỹ Thuật TP.HCM"
    ]
    default_categories = payload.get("categories") or [
        "Toán cao cấp", "Cấu trúc dữ liệu & Giải thuật", "Cơ sở dữ liệu",
        "Mạng máy tính", "Hệ điều hành", "Kinh tế vi mô", "Marketing căn bản"
    ]

    inserted = {"schools": 0, "categories": 0}

    # Dùng upsert để tránh race condition; nếu trùng thì update no-op
    for name in default_schools:
        try:
            mongo_collections.schools.update_one(
                {"name": name}, {"$setOnInsert": {"name": name}}, upsert=True
            )
            inserted["schools"] += 1
        except DuplicateKeyError:
            pass

    for name in default_categories:
        try:
            mongo_collections.categories.update_one(
                {"name": name}, {"$setOnInsert": {"name": name}}, upsert=True
            )
            inserted["categories"] += 1
        except DuplicateKeyError:
            pass

    return jsonify({"message": "Seed completed (idempotent)", "inserted": inserted}), 200
