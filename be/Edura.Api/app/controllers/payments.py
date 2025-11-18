from flask import Blueprint, request, jsonify
from datetime import datetime
from bson import ObjectId
import math

from app.services.mongo_service import mongo_collections as dbs
from app.controllers.auth import decode_jwt_strict

payments_bp = Blueprint('payments', __name__, url_prefix='/api/payments')

def _cur_user():
    token = request.headers.get('Authorization','').replace('Bearer ','').strip()
    p = decode_jwt_strict(token)
    return ObjectId(p.get('sub') or p.get('userId') or p.get('id'))

@payments_bp.post('/topup')
def topup():
    user_id = _cur_user()
    body = request.get_json(force=True) or {}
    amount = int(body.get("amountVND", 0))
    if amount < 20000:
        return jsonify({"error":"MIN_20000"}), 400
    # quy tắc: mỗi 20k => 50 điểm (lấy floor)
    points = (amount // 20000) * 50

    dbs.users.update_one({"_id": user_id}, {"$inc": {"points": points}})
    dbs.point_txns.insert_one({
        "userId": user_id, "type": "topup", "points": points,
        "meta": {"amountVND": amount}, "createdAt": datetime.utcnow()
    })
    u = dbs.users.find_one({"_id": user_id}, {"points":1})
    return jsonify({"added": points, "balance": int(u.get("points",0))})
