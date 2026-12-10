"""
data_manager.py
생활용품 개봉일과 사용기간을 관리하는 데이터 저장 및 관리 모듈.
"""

import os
import csv
import json
import calendar
from datetime import datetime, date
from typing import List, Dict, Any, Optional
from storage import _atomic_write

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PRODUCTS_FILE = os.path.join(DATA_DIR, "products.csv")
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

FIELDNAMES = [
    "id",
    "name",
    "category",
    "open_date",
    "period_months",
    "usage_status",
    "completed_date",
    "end_date",
    "period_display",
    "deleted_date",
]
DEFAULT_ALERT_DAYS = 30
IN_USE = "사용중"
COMPLETED = "사용완료"
TRASHED = "휴지통"


def validate_date(date_str: str, allow_empty: bool = False) -> bool:
    """날짜 형식(YYYY-MM-DD)의 유효성을 검사합니다."""
    if not date_str:
        if allow_empty:
            return True
        raise ValueError("날짜가 입력되지 않았습니다.")

    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        raise ValueError(f"올바르지 않은 날짜 형식입니다: '{date_str}'. (YYYY-MM-DD 형식이어야 합니다.)")


def validate_period_months(period_months: Any) -> int:
    """사용 개월 수(양의 정수)의 유효성을 검사하고 int로 반환합니다."""
    try:
        val = int(period_months)
        if val <= 0:
            raise ValueError
        return val
    except (ValueError, TypeError):
        raise ValueError(f"사용 기간(개월)은 1 이상의 양의 정수여야 합니다: '{period_months}'")


def init_storage(filepath: str = PRODUCTS_FILE) -> None:
    """저장 디렉토리와 products.csv 파일이 없으면 자동 생성합니다."""
    parent_dir = os.path.dirname(os.path.abspath(filepath))
    if parent_dir and not os.path.exists(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)

    if not os.path.exists(filepath):
        with open(filepath, mode="w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()


def load_products(filepath: str = PRODUCTS_FILE) -> List[Dict[str, Any]]:
    """data/products.csv 파일에서 제품 목록을 불러옵니다."""
    if not os.path.exists(filepath):
        init_storage(filepath)
        return []

    products = []
    with open(filepath, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row:
                continue
            try:
                period_months = int(str(row.get('period_months', '') or 0).strip())
                end_date = str(row.get('end_date') or '').strip()
                period_display = str(row.get('period_display') or '').strip()
                if not period_display:
                    if period_months > 0:
                        period_display = f"{period_months}개월"
                    elif end_date:
                        period_display = "종료일 지정"
                    else:
                        period_display = "-"
                product = {
                    'id': int(str(row['id']).strip()),
                    'name': str(row.get('name', '')).strip(),
                    'category': str(row.get('category', '')).strip(),
                    'open_date': str(row.get('open_date', '')).strip(),
                    'period_months': period_months,
                    'usage_status': row.get('usage_status') or IN_USE,
                    'completed_date': row.get('completed_date') or '',
                    'end_date': end_date,
                    'period_display': period_display,
                    'deleted_date': str(row.get('deleted_date') or '').strip(),
                }
                products.append(product)
            except (ValueError, KeyError, TypeError):
                continue
    return products


def save_products(products: List[Dict[str, Any]], filepath: str = PRODUCTS_FILE) -> None:
    """제품 목록을 data/products.csv 파일에 저장합니다."""
    def write_csv(f):
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for prod in products:
            row = {
                'id': prod.get('id', ''),
                'name': prod.get('name', ''),
                'category': prod.get('category', ''),
                'open_date': prod.get('open_date', ''),
                'period_months': prod.get('period_months', ''),
                'usage_status': prod.get('usage_status', IN_USE),
                'completed_date': prod.get('completed_date', ''),
                'end_date': prod.get('end_date', ''),
                'period_display': prod.get('period_display', ''),
                'deleted_date': prod.get('deleted_date', ''),
            }
            writer.writerow(row)

    _atomic_write(os.path.abspath(filepath), write_csv, "utf-8-sig")


def add_product(
    name: str,
    category: str,
    open_date: str,
    period_months: int,
    filepath: str = PRODUCTS_FILE
) -> Dict[str, Any]:
    """새로운 제품을 등록하고 data/products.csv에 저장합니다."""
    if not name or not name.strip():
        raise ValueError("제품 이름(name)은 필수 입력 항목입니다.")

    validate_date(open_date.strip(), allow_empty=False)
    valid_period = validate_period_months(period_months)

    products = load_products(filepath)

    # 새 id 생성 (기존 최대 id + 1)
    existing_ids = [p['id'] for p in products if isinstance(p['id'], int)]
    new_id = max(existing_ids, default=0) + 1

    new_product = {
        'id': new_id,
        'name': name.strip(),
        'category': category.strip(),
        'open_date': open_date.strip(),
        'period_months': valid_period,
        'usage_status': IN_USE,
        'completed_date': '',
    }

    products.append(new_product)
    save_products(products, filepath)
    return new_product


def update_product(
    product_id: int,
    filepath: str = PRODUCTS_FILE,
    **kwargs
) -> Optional[Dict[str, Any]]:
    """기존 제품 정보를 수정하고 data/products.csv에 반영합니다."""
    products = load_products(filepath)
    target_idx = None

    for idx, p in enumerate(products):
        if str(p['id']) == str(product_id):
            target_idx = idx
            break

    if target_idx is None:
        raise ValueError(f"ID가 {product_id}인 제품을 찾을 수 없습니다.")

    target = products[target_idx]
    if target['usage_status'] in (COMPLETED, TRASHED):
        raise ValueError("사용 완료 또는 휴지통 항목은 수정할 수 없습니다.")

    if 'name' in kwargs:
        if not kwargs['name'] or not kwargs['name'].strip():
            raise ValueError("제품 이름(name)은 비워둘 수 없습니다.")
        target['name'] = kwargs['name'].strip()

    if 'category' in kwargs:
        target['category'] = kwargs['category'].strip()

    if 'open_date' in kwargs:
        validate_date(kwargs['open_date'].strip(), allow_empty=False)
        target['open_date'] = kwargs['open_date'].strip()

    if 'period_months' in kwargs:
        valid_period = validate_period_months(kwargs['period_months'])
        target['period_months'] = valid_period

    save_products(products, filepath)
    return target


def delete_product(product_id: int, filepath: str = PRODUCTS_FILE) -> bool:
    """지정한 ID의 제품을 삭제하고 data/products.csv에 반영합니다."""
    products = load_products(filepath)
    original_len = len(products)
    products = [p for p in products if str(p['id']) != str(product_id) or p['usage_status'] == COMPLETED]

    if len(products) == original_len:
        return False

    save_products(products, filepath)
    return True


def complete_product(product_id: int, completed_date: str, filepath: str = PRODUCTS_FILE) -> bool:
    """사용 완료일을 확인하고 선택한 제품을 이력에 보관합니다."""
    completed_date = completed_date.strip()
    validate_date(completed_date)
    completed = datetime.strptime(completed_date, "%Y-%m-%d").date()
    if completed.isoformat() != completed_date:
        raise ValueError("사용 완료일은 YYYY-MM-DD 형식으로 입력해 주세요.")
    if completed > date.today():
        raise ValueError("사용 완료일은 오늘 이후로 지정할 수 없습니다.")

    products = load_products(filepath)
    for product in products:
        if product['id'] == product_id and product['usage_status'] not in (COMPLETED, TRASHED):
            opened = datetime.strptime(product['open_date'], "%Y-%m-%d").date()
            if completed < opened:
                raise ValueError("사용 완료일은 개봉일보다 빠를 수 없습니다.")
            product.update(usage_status=COMPLETED, completed_date=completed_date)
            save_products(products, filepath)
            return True
    return False


def trash_product(product_id: int, deleted_date: Optional[str] = None, filepath: str = PRODUCTS_FILE) -> bool:
    """제품을 영구 삭제하지 않고 휴지통으로 이동합니다."""
    clean_date = (deleted_date or date.today().isoformat()).strip()
    products = load_products(filepath)
    for product in products:
        if str(product['id']) == str(product_id) and product['usage_status'] not in (COMPLETED, TRASHED):
            product['usage_status'] = TRASHED
            product['deleted_date'] = clean_date
            save_products(products, filepath)
            return True
    return False


def restore_product(product_id: int, filepath: str = PRODUCTS_FILE) -> bool:
    """휴지통에 있는 제품을 다시 사용중(전체 제품)으로 복원합니다."""
    products = load_products(filepath)
    for product in products:
        if str(product['id']) == str(product_id) and product['usage_status'] == TRASHED:
            product['usage_status'] = IN_USE
            product['deleted_date'] = ''
            save_products(products, filepath)
            return True
    return False


def empty_trash(filepath: str = PRODUCTS_FILE) -> int:
    """휴지통의 모든 제품을 영구 삭제하고 삭제된 개수를 반환합니다."""
    products = load_products(filepath)
    kept = [p for p in products if p['usage_status'] != TRASHED]
    removed = len(products) - len(kept)
    if removed > 0:
        save_products(kept, filepath)
    return removed


def get_trashed_products(filepath: str = PRODUCTS_FILE) -> List[Dict[str, Any]]:
    """휴지통에 보관된 제품 목록을 최근 삭제순으로 반환합니다."""
    trashed = [p for p in load_products(filepath) if p['usage_status'] == TRASHED]
    return sorted(trashed, key=lambda p: (p.get('deleted_date', ''), p['id']), reverse=True)


def load_config(filepath: str = CONFIG_FILE) -> Dict[str, Any]:
    """config.json 파일에서 환경설정(임박 기준일 등)을 불러옵니다."""
    default_config = {"alert_days": DEFAULT_ALERT_DAYS}

    if not os.path.exists(filepath):
        save_config(default_config, filepath)
        return default_config

    try:
        with open(filepath, mode="r", encoding="utf-8") as f:
            config = json.load(f)
        if not isinstance(config, dict):
            config = dict(default_config)
        try:
            alert_days = int(config.get("alert_days", DEFAULT_ALERT_DAYS))
            if alert_days <= 0:
                raise ValueError
            config["alert_days"] = alert_days
        except (ValueError, TypeError):
            config["alert_days"] = DEFAULT_ALERT_DAYS
        return config
    except (json.JSONDecodeError, IOError):
        save_config(default_config, filepath)
        return default_config


def save_config(config: Dict[str, Any], filepath: str = CONFIG_FILE) -> None:
    """config.json 파일에 설정을 저장합니다."""
    parent_dir = os.path.dirname(os.path.abspath(filepath))
    if parent_dir and not os.path.exists(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)

    to_save = dict(config)
    if 'alert_days' in to_save:
        try:
            val = int(to_save['alert_days'])
            if val <= 0:
                raise ValueError
            to_save['alert_days'] = val
        except (ValueError, TypeError):
            raise ValueError(f"alert_days는 1 이상의 양의 정수여야 합니다: {to_save['alert_days']}")

    _atomic_write(os.path.abspath(filepath), lambda f: json.dump(to_save, f, indent=4, ensure_ascii=False), "utf-8")


def calculate_end_date(open_date_str: str, period_months: int) -> str:
    """
    개봉일(YYYY-MM-DD)에 사용 가능 개월 수를 더해 사용 종료일(YYYY-MM-DD)을 계산합니다.
    월말 날짜 초과(예: 1월 31일 + 1개월 -> 2월 28일/29일)를 해당 월의 말일로 자동 보정합니다.
    """
    cleaned_date = open_date_str.strip() if isinstance(open_date_str, str) else ""
    validate_date(cleaned_date, allow_empty=False)
    valid_months = validate_period_months(period_months)

    open_dt = datetime.strptime(cleaned_date, "%Y-%m-%d").date()

    total_months = open_dt.month + valid_months
    new_year = open_dt.year + (total_months - 1) // 12
    new_month = (total_months - 1) % 12 + 1

    max_day = calendar.monthrange(new_year, new_month)[1]
    new_day = min(open_dt.day, max_day)

    return date(new_year, new_month, new_day).strftime("%Y-%m-%d")


def calculate_remaining_days(end_date_str: str, base_date: Optional[date] = None) -> int:
    """
    기준일(기본값: 오늘)로부터 사용 종료일까지 남은 일수를 계산합니다.
    양수: 남은 일수, 0: 오늘 만료, 음수: 만료 후 경과 일수
    """
    cleaned_date = end_date_str.strip() if isinstance(end_date_str, str) else ""
    validate_date(cleaned_date, allow_empty=False)

    if base_date is None:
        base_date = date.today()

    end_dt = datetime.strptime(cleaned_date, "%Y-%m-%d").date()
    return (end_dt - base_date).days


def get_product_status(remaining_days: int, alert_days: Optional[int] = None) -> str:
    """
    남은 일수와 설정된 임박 기준일(기본값: config.json의 alert_days)을 기준으로 상태를 판정합니다.
    - remaining_days < 0: '기간만료'
    - 0 <= remaining_days <= alert_days: '기간임박'
    - remaining_days > alert_days: '사용가능'
    """
    if alert_days is None:
        alert_days = load_config().get("alert_days", DEFAULT_ALERT_DAYS)

    if remaining_days < 0:
        return "기간만료"
    if remaining_days <= alert_days:
        return "기간임박"
    return "사용가능"


def enrich_product(
    product: Dict[str, Any],
    alert_days: Optional[int] = None,
    base_date: Optional[date] = None,
) -> Dict[str, Any]:
    """제품 딕셔너리에 end_date, remaining_days, status 계산 필드를 추가해 반환합니다."""
    if alert_days is None:
        alert_days = load_config().get("alert_days", DEFAULT_ALERT_DAYS)

    enriched = dict(product)
    try:
        months = int(product.get("period_months") or 0)
        if months > 0:
            end_date = calculate_end_date(product["open_date"], months)
        else:
            validate_date(product["open_date"].strip(), allow_empty=False)
            custom_end = str(product.get("end_date") or "").strip()
            validate_date(custom_end, allow_empty=False)
            end_date = custom_end
        remaining_days = calculate_remaining_days(end_date, base_date=base_date)
        status = get_product_status(remaining_days, alert_days=alert_days)
    except (ValueError, KeyError, TypeError):
        end_date = "-"
        remaining_days = 0
        status = "계산오류"

    if not enriched.get("period_display"):
        months_val = enriched.get("period_months") or 0
        enriched["period_display"] = f"{months_val}개월" if int(months_val) > 0 else "종료일 지정"
    enriched["end_date"] = end_date
    enriched["remaining_days"] = remaining_days
    enriched["status"] = status
    return enriched


def get_products_with_status(
    alert_days: Optional[int] = None,
    base_date: Optional[date] = None,
    filepath: str = PRODUCTS_FILE,
) -> List[Dict[str, Any]]:
    """전체 제품 목록을 불러와 종료일, 남은 기간, 상태를 계산하여 반환합니다."""
    if alert_days is None:
        alert_days = load_config().get("alert_days", DEFAULT_ALERT_DAYS)

    products = load_products(filepath)
    return [
        enrich_product(p, alert_days=alert_days, base_date=base_date)
        for p in products if p['usage_status'] not in (COMPLETED, TRASHED)
    ]


def search_products(products, query="", category=None, status=None, sort_by_remaining=False):
    """활성 제품에 제품명·분류·상태 조건을 함께 적용합니다."""
    query = query.strip().casefold()
    matches = [
        p for p in products
        if query in p['name'].casefold()
        and (category is None or p['category'] == category)
        and (status is None or p['status'] == status)
    ]
    if sort_by_remaining:
        matches.sort(key=lambda p: (p['status'] == '계산오류', p['remaining_days'], p['id']))
    return matches


def get_completed_products(filepath: str = PRODUCTS_FILE) -> List[Dict[str, Any]]:
    """최근 완료일 순서로 사용 완료 이력을 반환합니다."""
    completed = [p for p in load_products(filepath) if p['usage_status'] == COMPLETED]
    return sorted(completed, key=lambda p: (p['completed_date'], p['id']), reverse=True)


def filter_products_by_status(
    status_filter: str,
    alert_days: Optional[int] = None,
    base_date: Optional[date] = None,
    filepath: str = PRODUCTS_FILE,
) -> List[Dict[str, Any]]:
    """상태('기간임박', '기간만료', '사용가능', '전체')에 따라 제품 목록을 필터링하고 남은 일수 오름차순으로 정렬합니다."""
    enriched = get_products_with_status(alert_days=alert_days, base_date=base_date, filepath=filepath)
    if status_filter == "전체":
        return enriched
    filtered = [p for p in enriched if p["status"] == status_filter]
    filtered.sort(key=lambda item: item["remaining_days"])
    return filtered


def get_summary_counts(
    alert_days: Optional[int] = None,
    base_date: Optional[date] = None,
    filepath: str = PRODUCTS_FILE,
) -> Dict[str, int]:
    """대시보드 요약 카드용 전체/임박/만료/사용가능 제품 수를 집계해 반환합니다."""
    enriched = get_products_with_status(alert_days=alert_days, base_date=base_date, filepath=filepath)
    return {
        "total": len(enriched),
        "urgent": sum(1 for p in enriched if p["status"] == "기간임박"),
        "expired": sum(1 for p in enriched if p["status"] == "기간만료"),
        "normal": sum(1 for p in enriched if p["status"] == "사용가능"),
    }


if __name__ == "__main__":
    print("=" * 60)
    print(" LifeCheck - data_manager.py 기능 점검")
    print("=" * 60)

    config = load_config()
    print(f"현재 설정(config.json): alert_days = {config['alert_days']}일")

    print("\n[말일 보정 계산 예시]")
    print("2026-01-31 + 1개월 ->", calculate_end_date("2026-01-31", 1))
    print("2024-01-31 + 1개월 (윤년) ->", calculate_end_date("2024-01-31", 1))

    print("\n[현재 data/products.csv 기준 상태 요약]")
    summary = get_summary_counts(alert_days=config["alert_days"])
    print(summary)
    for item in get_products_with_status(alert_days=config["alert_days"]):
        print(f"- [{item['id']}] {item['name']} | 종료일: {item['end_date']} | 남은 일수: {item['remaining_days']}일 | 상태: {item['status']}")
