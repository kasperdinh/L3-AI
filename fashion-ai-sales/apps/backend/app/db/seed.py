from __future__ import annotations

import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "sales.db"

COLOR_CODES = {
    "Trắng": "WHT",
    "Đen": "BLK",
    "Xanh nhạt": "LBL",
    "Xanh navy": "NVY",
    "Xám": "GRY",
    "Be": "BGE",
    "Kem": "CRM",
    "Xanh rêu": "OLV",
    "Nâu": "BRN",
    "Xanh dương": "BLU",
    "Hồng pastel": "PNK",
    "Xám đậm": "DGR",
}

PRODUCTS = [
    # Shirts (Nam & Nữ)
    {
        "id": "shirt-bamboo-01",
        "name": "Sơ mi Bamboo Công sở Ít Nhăn",
        "category": "shirt",
        "gender": "male",
        "fit": "regular",
        "fabric": "Bamboo pha Cotton",
        "features": ["thoáng khí", "ít nhăn", "công sở", "nhanh khô"],
        "price_vnd": 420000,
        "description": "Sơ mi dài tay chất liệu sợi tre pha cotton thoáng mát, giữ form cả ngày làm việc.",
        "care_note": "Giặt máy chế độ nhẹ, giũ phẳng trước khi phơi.",
        "sizes": ["S", "M", "L", "XL", "XXL"],
        "colors": ["Trắng", "Xanh nhạt", "Xanh navy"],
    },
    {
        "id": "shirt-oxford-02",
        "name": "Sơ mi Oxford Slim Fit",
        "category": "shirt",
        "gender": "male",
        "fit": "slim",
        "fabric": "Cotton Oxford",
        "features": ["thấm hút mồ hôi", "đứng form", "công sở"],
        "price_vnd": 389000,
        "description": "Sơ mi Oxford dệt nổi nhẹ, tôn dáng gọn gàng cho môi trường công sở và gặp gỡ đối tác.",
        "care_note": "Giặt nước lạnh dưới 30°C, ủi nhiệt trung bình.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Trắng", "Xanh nhạt", "Xám"],
    },
    {
        "id": "shirt-linen-03",
        "name": "Sơ mi Linen Tay Dài Thoáng Mát",
        "category": "shirt",
        "gender": "unisex",
        "fit": "oversize",
        "fabric": "Linen tự nhiên",
        "features": ["thoáng khí", "mùa hè", "du lịch", "nhẹ"],
        "price_vnd": 450000,
        "description": "Áo sơ mi linen phóng khoáng, cực kỳ thoáng mát cho thời tiết nóng ẩm hoặc du lịch biển.",
        "care_note": "Giặt tay, không vắt mạnh, phơi râm.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Be", "Trắng", "Xanh rêu"],
    },
    {
        "id": "shirt-noniron-04",
        "name": "Sơ mi Công sở Chống Nhăn Cao Cấp",
        "category": "shirt",
        "gender": "male",
        "fit": "regular",
        "fabric": "Cotton pha Polyester",
        "features": ["chống nhăn", "ít nhăn", "công sở", "co giãn nhẹ"],
        "price_vnd": 490000,
        "description": "Xử lý chống nhăn tiện lợi cho người thường xuyên di chuyển, không cần ủi nhiều.",
        "care_note": "Giặt nhẹ, phơi bằng móc để giữ phẳng.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Trắng", "Xanh dương", "Xám"],
    },
    {
        "id": "shirt-women-silk-05",
        "name": "Sơ mi Nữ Cotton Lụa Công sở",
        "category": "shirt",
        "gender": "female",
        "fit": "regular",
        "fabric": "Cotton pha Lụa",
        "features": ["mềm mịn", "thoáng khí", "ít nhăn", "công sở"],
        "price_vnd": 399000,
        "description": "Sơ mi nữ rủ nhẹ thanh lịch, dễ phối quần tây hoặc chân váy đi làm.",
        "care_note": "Dùng túi giặt, tránh sấy nhiệt cao.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Trắng", "Kem", "Hồng pastel"],
    },
    {
        "id": "shirt-women-linen-06",
        "name": "Sơ mi Nữ Linen Cổ V Thoáng Mát",
        "category": "shirt",
        "gender": "female",
        "fit": "oversize",
        "fabric": "Linen pha Cotton",
        "features": ["thoáng khí", "mùa hè", "mềm nhẹ"],
        "price_vnd": 360000,
        "description": "Form rộng nhẹ, cổ V tôn dáng, phù hợp đi chơi cuối tuần hoặc du lịch.",
        "care_note": "Giặt nhẹ nước lạnh, phơi nơi thoáng gió.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Kem", "Trắng", "Be"],
    },
    # T-shirts
    {
        "id": "tee-compact-01",
        "name": "Áo Thun Cotton Compact Cổ Tròn",
        "category": "tshirt",
        "gender": "unisex",
        "fit": "regular",
        "fabric": "Cotton 100% Compact",
        "features": ["thoáng khí", "thấm hút mồ hôi", "mềm mại", "bền màu"],
        "price_vnd": 199000,
        "description": "Áo thun cơ bản dệt compact ít xù lông, mặc hàng ngày cực êm.",
        "care_note": "Lộn trái khi giặt, tránh sấy nhiệt cao.",
        "sizes": ["S", "M", "L", "XL", "XXL"],
        "colors": ["Trắng", "Đen", "Xám", "Xanh navy"],
    },
    {
        "id": "tee-oversize-02",
        "name": "Áo Thun Oversize Heavyweight",
        "category": "tshirt",
        "gender": "unisex",
        "fit": "oversize",
        "fabric": "Cotton 250gsm",
        "features": ["đứng form", "thấm hút mồ hôi", "dày dặn"],
        "price_vnd": 259000,
        "description": "Vải dày 250gsm đứng form, không lộ dáng, phong cách trẻ trung.",
        "care_note": "Giặt nước lạnh, phơi ngang tránh giãn cổ.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Kem", "Xanh rêu", "Nâu"],
    },
    {
        "id": "tee-sport-03",
        "name": "Áo Thun Dry-Fit Co Giãn 4 Chiều",
        "category": "tshirt",
        "gender": "male",
        "fit": "slim",
        "fabric": "Polyester kỹ thuật",
        "features": ["nhanh khô", "co giãn", "thoáng khí", "thể thao"],
        "price_vnd": 229000,
        "description": "Thoát ẩm nhanh, co giãn linh hoạt cho chạy bộ, gym hoặc di chuyển ngoài trời.",
        "care_note": "Không dùng nước xả vải, phơi râm.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Xám", "Xanh dương"],
    },
    {
        "id": "tee-women-rib-04",
        "name": "Áo Thun Nữ Rib Cotton Co Giãn",
        "category": "tshirt",
        "gender": "female",
        "fit": "slim",
        "fabric": "Cotton gân pha Spandex",
        "features": ["co giãn", "ôm dáng", "mềm mại"],
        "price_vnd": 219000,
        "description": "Chất gân co giãn ôm vừa vặn, dễ phối quần cạp cao hoặc khoác blazer.",
        "care_note": "Giặt nhẹ, không vắt xoắn mạnh.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Trắng", "Đen", "Be", "Hồng pastel"],
    },
    # Polos
    {
        "id": "polo-pique-01",
        "name": "Áo Polo Pique Công sở Thanh Lịch",
        "category": "polo",
        "gender": "male",
        "fit": "regular",
        "fabric": "Cotton Pique pha Spandex",
        "features": ["co giãn", "thoáng khí", "ít nhăn", "công sở"],
        "price_vnd": 329000,
        "description": "Cổ bẻ đứng form, thấm hút mồ hôi tốt, mặc đi làm hay đi chơi đều gọn gàng.",
        "care_note": "Giặt nhẹ dưới 30°C, cài cúc trước khi phơi.",
        "sizes": ["S", "M", "L", "XL", "XXL"],
        "colors": ["Xanh navy", "Trắng", "Đen", "Xám"],
    },
    {
        "id": "polo-cafe-02",
        "name": "Áo Polo Sợi Cafe Khử Mùi",
        "category": "polo",
        "gender": "male",
        "fit": "slim",
        "fabric": "Sợi Cafe pha Polyester",
        "features": ["khử mùi", "nhanh khô", "thoáng khí", "ít nhăn"],
        "price_vnd": 359000,
        "description": "Ứng dụng sợi bã cà phê giúp hạn chế mùi và khô nhanh gấp đôi cotton thường.",
        "care_note": "Giặt máy nhẹ, tránh tẩy mạnh.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Xanh rêu", "Be"],
    },
    {
        "id": "polo-women-03",
        "name": "Áo Polo Nữ Cotton Mềm",
        "category": "polo",
        "gender": "female",
        "fit": "regular",
        "fabric": "Cotton 95% pha Spandex 5%",
        "features": ["co giãn", "mềm mại", "thoáng khí"],
        "price_vnd": 299000,
        "description": "Thiết kế tối giản, năng động và lịch sự cho cả đi học lẫn đi làm.",
        "care_note": "Lộn trái khi giặt, tránh phơi nắng gắt.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Trắng", "Kem", "Xanh navy"],
    },
    # Trousers & Chinos
    {
        "id": "trouser-office-01",
        "name": "Quần Tây Nam Co Giãn Ít Nhăn",
        "category": "trousers",
        "gender": "male",
        "fit": "regular",
        "fabric": "Cotton pha Polyester & Spandex",
        "features": ["ít nhăn", "co giãn", "công sở", "đứng form"],
        "price_vnd": 469000,
        "description": "Cạp quần thoải mái, ống đứng hiện đại, giữ ly gọn gàng suốt ngày dài.",
        "care_note": "Giặt nhẹ, treo móc kẹp để giữ nếp ly.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Xám đậm", "Xanh navy"],
    },
    {
        "id": "trouser-chinos-02",
        "name": "Quần Chinos Slim Fit Co Giãn",
        "category": "trousers",
        "gender": "male",
        "fit": "slim",
        "fabric": "Twill Cotton pha Spandex",
        "features": ["co giãn", "bền đẹp", "smart-casual"],
        "price_vnd": 439000,
        "description": "Vải kaki mềm co giãn nhẹ, thay thế linh hoạt cho quần tây khi muốn trẻ trung hơn.",
        "care_note": "Giặt nước lạnh, tránh sấy nhiệt cao.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Be", "Xanh rêu", "Đen", "Xanh navy"],
    },
    {
        "id": "trouser-women-wide-03",
        "name": "Quần Tây Nữ Ống Đứng Cạp Cao",
        "category": "trousers",
        "gender": "female",
        "fit": "regular",
        "fabric": "Polyester pha Rayon & Spandex",
        "features": ["ít nhăn", "co giãn nhẹ", "công sở", "tôn dáng"],
        "price_vnd": 449000,
        "description": "Cạp cao hack dáng, vải rủ nhẹ thoáng mát, mặc công sở cả ngày không bí.",
        "care_note": "Giặt nhẹ, ủi nhiệt thấp qua lớp vải mỏng.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Kem", "Xám"],
    },
    {
        "id": "trouser-linen-04",
        "name": "Quần Linen Ống Suông Mùa Hè",
        "category": "trousers",
        "gender": "unisex",
        "fit": "oversize",
        "fabric": "Linen pha Cotton",
        "features": ["thoáng khí", "mùa hè", "du lịch", "nhẹ"],
        "price_vnd": 419000,
        "description": "Lưng thun có dây rút, mặc thoải mái cho những chuyến đi biển hoặc ngày nắng nóng.",
        "care_note": "Giặt nhẹ nước lạnh, không vắt mạnh.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Be", "Trắng", "Nâu"],
    },
    # Jeans
    {
        "id": "jeans-slim-01",
        "name": "Quần Jeans Nam Slim Co Giãn",
        "category": "jeans",
        "gender": "male",
        "fit": "slim",
        "fabric": "Denim pha 2% Spandex",
        "features": ["co giãn", "bền chắc", "đứng form"],
        "price_vnd": 549000,
        "description": "Denim dày vừa phải pha spandex giúp ngồi lái xe hay vận động vẫn thoải mái.",
        "care_note": "Lộn trái, giặt riêng 3 lần đầu.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Xanh dương", "Đen", "Xám đậm"],
    },
    {
        "id": "jeans-straight-02",
        "name": "Quần Jeans Ống Suông Cổ Điển",
        "category": "jeans",
        "gender": "unisex",
        "fit": "regular",
        "fabric": "Denim 100% Cotton",
        "features": ["đứng form", "bền chắc"],
        "price_vnd": 589000,
        "description": "Dáng suông thoải mái che khuyết điểm chân, phối tốt với áo thun oversize hoặc sơ mi.",
        "care_note": "Hạn chế giặt thường xuyên để giữ màu.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Xanh dương", "Đen"],
    },
    {
        "id": "jeans-women-03",
        "name": "Quần Jeans Nữ Cạp Cao Ống Đứng",
        "category": "jeans",
        "gender": "female",
        "fit": "regular",
        "fabric": "Denim pha 3% Spandex",
        "features": ["co giãn", "tôn dáng", "bền chắc"],
        "price_vnd": 529000,
        "description": "Form cạp cao tôn eo, chất denim mềm co giãn tốt cho cả ngày dài.",
        "care_note": "Lộn trái trước khi giặt, tránh sấy nóng.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Xanh dương", "Xám", "Đen"],
    },
    # Jackets & Blazers
    {
        "id": "jacket-wind-01",
        "name": "Áo Khoác Gió Trượt Nước Nhẹ",
        "category": "jacket",
        "gender": "unisex",
        "fit": "regular",
        "fabric": "Polyester kỹ thuật",
        "features": ["chống nước nhẹ", "chắn gió", "nhanh khô", "nhẹ"],
        "price_vnd": 499000,
        "description": "Chắn gió và trượt nước nhẹ khi đi mưa phùn, có mũ gấp gọn và túi khóa kéo.",
        "care_note": "Lau bằng khăn ẩm hoặc giặt nhẹ, không ủi nhiệt cao.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Xanh rêu", "Xám", "Be"],
    },
    {
        "id": "jacket-bomber-02",
        "name": "Áo Khoác Bomber Tối Giản",
        "category": "jacket",
        "gender": "male",
        "fit": "regular",
        "fabric": "Polyester pha Cotton",
        "features": ["chắn gió", "giữ ấm nhẹ", "ít nhăn"],
        "price_vnd": 599000,
        "description": "Thiết kế tối giản dễ khoác ngoài áo thun hoặc polo khi trời se lạnh.",
        "care_note": "Giặt máy nhẹ, tránh tẩy mạnh.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Xanh navy", "Xanh rêu"],
    },
    {
        "id": "blazer-men-01",
        "name": "Blazer Nam Wool Blend Công sở",
        "category": "blazer",
        "gender": "male",
        "fit": "regular",
        "fabric": "Wool Blend (Len pha)",
        "features": ["đứng form", "ít nhăn", "công sở", "giữ ấm nhẹ"],
        "price_vnd": 1290000,
        "description": "Đệm vai vừa phải, lót trong thoáng, phù hợp họp hành, sự kiện hoặc tiệc cưới.",
        "care_note": "Ưu tiên giặt khô, treo móc bản to.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Đen", "Xanh navy", "Xám đậm"],
    },
    {
        "id": "blazer-women-02",
        "name": "Blazer Nữ Form Rộng Hiện Đại",
        "category": "blazer",
        "gender": "female",
        "fit": "oversize",
        "fabric": "Polyester pha Viscose",
        "features": ["đứng form", "ít nhăn", "công sở"],
        "price_vnd": 890000,
        "description": "Blazer nữ màu trung tính thanh lịch, dễ khoác ngoài sơ mi hoặc áo thun.",
        "care_note": "Giặt khô hoặc giặt tay nhẹ, treo giữ form.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Kem", "Đen", "Xám"],
    },
    # Shorts
    {
        "id": "shorts-kaki-01",
        "name": "Quần Short Kaki Co Giãn",
        "category": "shorts",
        "gender": "male",
        "fit": "regular",
        "fabric": "Cotton Twill pha Spandex",
        "features": ["co giãn", "thoáng khí", "mùa hè"],
        "price_vnd": 279000,
        "description": "Dài trên gối gọn gàng, thích hợp đi chơi cuối tuần hoặc du lịch.",
        "care_note": "Giặt nước lạnh, phơi nơi thoáng mát.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Be", "Xanh navy", "Xanh rêu"],
    },
    {
        "id": "shorts-linen-02",
        "name": "Quần Short Linen Nữ Lưng Cao",
        "category": "shorts",
        "gender": "female",
        "fit": "regular",
        "fabric": "Linen pha Cotton",
        "features": ["thoáng khí", "mùa hè", "du lịch"],
        "price_vnd": 269000,
        "description": "Lưng cao thoải mái, nhẹ mát cho ngày hè năng động.",
        "care_note": "Giặt nhẹ, phơi râm.",
        "sizes": ["S", "M", "L", "XL"],
        "colors": ["Kem", "Be", "Trắng"],
    },
]

SIZE_CHARTS = [
    # top male
    ("top", "male", "S", 160, 167, 50, 58, 88, 93, None, None, None, None, 66),
    ("top", "male", "M", 168, 173, 59, 67, 94, 99, None, None, None, None, 68),
    ("top", "male", "L", 173, 178, 68, 76, 100, 105, None, None, None, None, 70),
    ("top", "male", "XL", 178, 184, 77, 86, 106, 112, None, None, None, None, 72),
    ("top", "male", "XXL", 184, 190, 87, 96, 113, 120, None, None, None, None, 74),
    # top female
    ("top", "female", "S", 150, 157, 42, 48, 80, 84, 62, 66, None, None, 58),
    ("top", "female", "M", 157, 163, 49, 55, 85, 89, 67, 71, None, None, 60),
    ("top", "female", "L", 163, 169, 56, 62, 90, 95, 72, 77, None, None, 62),
    ("top", "female", "XL", 169, 175, 63, 70, 96, 102, 78, 84, None, None, 64),
    # bottom male
    ("bottom", "male", "S", 160, 167, 50, 58, None, None, 72, 75, 88, 92, 95),
    ("bottom", "male", "M", 168, 173, 59, 67, None, None, 76, 80, 93, 97, 97),
    ("bottom", "male", "L", 173, 178, 68, 76, None, None, 81, 85, 98, 102, 99),
    ("bottom", "male", "XL", 178, 184, 77, 86, None, None, 86, 91, 103, 108, 101),
    # bottom female
    ("bottom", "female", "S", 150, 157, 42, 48, None, None, 62, 65, 86, 90, 92),
    ("bottom", "female", "M", 157, 163, 49, 55, None, None, 66, 70, 91, 95, 94),
    ("bottom", "female", "L", 163, 169, 56, 62, None, None, 71, 75, 96, 100, 96),
    ("bottom", "female", "XL", 169, 175, 63, 70, None, None, 76, 81, 101, 106, 98),
]

PROMO_CODES = [
    ("WELCOME10", 10, 300000, 100000, "Giảm 10% (tối đa 100.000đ) cho đơn từ 300.000đ"),
    ("COMBO15", 15, 800000, 150000, "Giảm 15% (tối đa 150.000đ) cho đơn từ 800.000đ"),
]

# Deterministic stock overrides to support edge-case testing (out-of-stock, low-stock)
STOCK_OVERRIDES = {
    "shirt-bamboo-01-XL-WHT": 0,
    "shirt-oxford-02-L-WHT": 1,
    "jacket-wind-01-M-BLK": 0,
    "blazer-men-01-L-NVY": 2,
}


def seed_database(db_path: Path = DEFAULT_DB_PATH) -> dict[str, int]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(schema_sql)
        conn.execute("PRAGMA foreign_keys = ON;")

        for p in PRODUCTS:
            conn.execute(
                """
                INSERT INTO products (
                    id, name, category, gender, fit, fabric, features_json,
                    price_vnd, description, care_note, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    category = excluded.category,
                    gender = excluded.gender,
                    fit = excluded.fit,
                    fabric = excluded.fabric,
                    features_json = excluded.features_json,
                    price_vnd = excluded.price_vnd,
                    description = excluded.description,
                    care_note = excluded.care_note,
                    is_active = 1
                """,
                (
                    p["id"],
                    p["name"],
                    p["category"],
                    p["gender"],
                    p["fit"],
                    p["fabric"],
                    json.dumps(p["features"], ensure_ascii=False),
                    p["price_vnd"],
                    p["description"],
                    p["care_note"],
                ),
            )

            for s_idx, size in enumerate(p["sizes"]):
                for c_idx, color in enumerate(p["colors"]):
                    color_code = COLOR_CODES[color]
                    sku_id = f"{p['id']}-{size}-{color_code}"
                    default_stock = 5 + ((len(p["id"]) + s_idx * 3 + c_idx * 2) % 12)
                    stock = STOCK_OVERRIDES.get(sku_id, default_stock)
                    conn.execute(
                        """
                        INSERT INTO product_skus (sku_id, product_id, size, color, stock)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(sku_id) DO UPDATE SET stock = excluded.stock
                        """,
                        (sku_id, p["id"], size, color, stock),
                    )

        for row in SIZE_CHARTS:
            conn.execute(
                """
                INSERT INTO size_charts (
                    garment_group, gender, size, height_min_cm, height_max_cm,
                    weight_min_kg, weight_max_kg, chest_min_cm, chest_max_cm,
                    waist_min_cm, waist_max_cm, hip_min_cm, hip_max_cm, garment_length_cm
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(garment_group, gender, size) DO UPDATE SET
                    height_min_cm = excluded.height_min_cm,
                    height_max_cm = excluded.height_max_cm,
                    weight_min_kg = excluded.weight_min_kg,
                    weight_max_kg = excluded.weight_max_kg,
                    chest_min_cm = excluded.chest_min_cm,
                    chest_max_cm = excluded.chest_max_cm,
                    waist_min_cm = excluded.waist_min_cm,
                    waist_max_cm = excluded.waist_max_cm,
                    hip_min_cm = excluded.hip_min_cm,
                    hip_max_cm = excluded.hip_max_cm,
                    garment_length_cm = excluded.garment_length_cm
                """,
                row,
            )

        for code, pct, min_order, max_disc, desc in PROMO_CODES:
            conn.execute(
                """
                INSERT INTO promo_codes (
                    code, discount_percent, min_order_vnd, max_discount_vnd, description, is_active
                ) VALUES (?, ?, ?, ?, ?, 1)
                ON CONFLICT(code) DO UPDATE SET
                    discount_percent = excluded.discount_percent,
                    min_order_vnd = excluded.min_order_vnd,
                    max_discount_vnd = excluded.max_discount_vnd,
                    description = excluded.description,
                    is_active = 1
                """,
                (code, pct, min_order, max_disc, desc),
            )

        conn.commit()
        counts = {
            "products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "product_skus": conn.execute("SELECT COUNT(*) FROM product_skus").fetchone()[0],
            "size_charts": conn.execute("SELECT COUNT(*) FROM size_charts").fetchone()[0],
            "promo_codes": conn.execute("SELECT COUNT(*) FROM promo_codes").fetchone()[0],
        }
        return counts
    finally:
        conn.close()


if __name__ == "__main__":
    summary = seed_database()
    print(f"Seeded SQLite database at {DEFAULT_DB_PATH}")
    print(json.dumps(summary, indent=2))
