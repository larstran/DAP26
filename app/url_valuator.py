"""Safe, single-listing CafeLand extraction using the project's existing parsers."""

from __future__ import annotations

import ipaddress
import re
import socket
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from crawler_rental import clean_text, parse_detail_page  # noqa: E402
from llm_extractor import triage_student_rental_record  # noqa: E402
from standardize_data import (  # noqa: E402
    NON_HCM_PROVINCES,
    categorize_student_property,
    extract_district,
    parse_area,
    parse_rental_price,
    to_int,
)


CAFELAND_HOST = "nhadat.cafeland.vn"
FEATURE_KEYS = (
    "dien_tich_m2",
    "property_type",
    "quan_huyen",
    "title_raw",
    "so_phong_ngu",
    "so_toilet",
    "has_gac_lung",
    "has_may_lanh",
    "is_full_furniture",
)
MAX_HTML_BYTES = 4 * 1024 * 1024
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s().-]*\d){8,10}(?!\d)")
CONTACT_SELECTOR = (
    ".block-contact-infor, .contact-info, .author-info, "
    "[class*='contact'], [id*='contact'], [class*='author'], "
    "[id*='author'], [class*='poster'], [id*='poster'], "
    "[class*='phone'], [id*='phone'], [class*='email'], [id*='email'], "
    "[class*='nguoi-dang'], [id*='nguoi-dang']"
)


class CafeLandError(ValueError):
    """A safe, user-displayable failure while checking one CafeLand listing."""


class _PinnedHTTPSAdapter(HTTPAdapter):
    """Connect only to a DNS-validated public IP while preserving TLS hostname checks."""

    def __init__(self, hostname: str, address: str) -> None:
        super().__init__(max_retries=0)
        self.hostname = hostname
        self.address = address

    def _connection_pool(self):
        return self.poolmanager.connection_from_host(
            self.address,
            port=443,
            scheme="https",
            pool_kwargs={
                "server_hostname": self.hostname,
                "assert_hostname": self.hostname,
            },
        )

    def get_connection_with_tls_context(
        self, request, verify, proxies=None, cert=None
    ):
        if proxies and any(proxies.values()):
            raise CafeLandError("Kết nối qua proxy không được phép.")
        return self._connection_pool()

    def get_connection(self, url, proxies=None):
        if proxies and any(proxies.values()):
            raise CafeLandError("Kết nối qua proxy không được phép.")
        return self._connection_pool()


class _MemoryResponse:
    status_code = 200

    def __init__(self, content: str) -> None:
        self.content = content.encode("utf-8")


class _MemorySession:
    """Adapter for the source parser, ensuring HTML is parsed without another GET."""

    def __init__(self, content: str) -> None:
        self.content = content
        self.get_count = 0

    def get(self, url: str, timeout: int = 12) -> _MemoryResponse:
        if self.get_count:
            raise CafeLandError("Mỗi lần kiểm tra chỉ được đọc một trang.")
        self.get_count += 1
        return _MemoryResponse(self.content)


def _validate_url(url: str) -> str:
    if not isinstance(url, str) or not url.strip():
        raise CafeLandError("Hãy nhập URL tin đăng CafeLand.")
    try:
        parsed = urlsplit(url.strip())
        port = parsed.port
    except ValueError as exc:
        raise CafeLandError("URL không hợp lệ.") from exc
    if (
        parsed.scheme.lower() != "https"
        or parsed.hostname != CAFELAND_HOST
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
    ):
        raise CafeLandError(
            "Chỉ chấp nhận URL HTTPS trên đúng tên miền nhadat.cafeland.vn."
        )
    return urlunsplit(("https", CAFELAND_HOST, parsed.path or "/", parsed.query, ""))


def _public_addresses() -> list[str]:
    try:
        records = socket.getaddrinfo(
            CAFELAND_HOST, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
        )
    except OSError as exc:
        raise CafeLandError("Không phân giải được tên miền CafeLand.") from exc

    addresses = list(dict.fromkeys(record[4][0] for record in records))
    if not addresses:
        raise CafeLandError("Tên miền CafeLand không có địa chỉ IP hợp lệ.")
    for address in addresses:
        try:
            parsed = ipaddress.ip_address(address.split("%", 1)[0])
        except ValueError as exc:
            raise CafeLandError("Không xác thực được địa chỉ IP CafeLand.") from exc
        if not parsed.is_global:
            raise CafeLandError("Tên miền CafeLand phân giải tới địa chỉ IP riêng.")
    return addresses


def _peer_address(response: requests.Response) -> str:
    raw_connection = getattr(response.raw, "_connection", None)
    sock = getattr(raw_connection, "sock", None)
    if sock is None:
        raise CafeLandError("Không xác thực được máy chủ CafeLand.")
    try:
        return ipaddress.ip_address(sock.getpeername()[0].split("%", 1)[0]).compressed
    except (OSError, ValueError, IndexError) as exc:
        raise CafeLandError("Không xác thực được máy chủ CafeLand.") from exc


def _sanitize_html(markup: str) -> str:
    soup = BeautifulSoup(markup, "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe", "form", "svg"]):
        tag.decompose()
    for node in list(soup.select(CONTACT_SELECTOR)):
        if node.parent is not None:
            node.decompose()
    for link in list(soup.select("a[href]")):
        href = str(link.get("href", "")).lower()
        if href.startswith(("tel:", "mailto:")) and link.parent is not None:
            link.decompose()
    for text_node in list(soup.find_all(string=True)):
        parent = text_node.parent
        if parent is None:
            continue
        if parent.name in {"script", "style"}:
            continue
        redacted = EMAIL_RE.sub("[đã ẩn]", str(text_node))
        redacted = PHONE_RE.sub("[đã ẩn]", redacted)
        if redacted != str(text_node):
            text_node.replace_with(redacted)
    return str(soup)


def _status(value: Any, source: str | None, note: str | None = None) -> dict[str, Any]:
    if value is None or value == "":
        return {"status": "missing", "source": None, "note": note}
    if source == "domain_default":
        return {"status": "default_imputed", "source": source, "note": note}
    return {"status": "extracted", "source": source, "note": note}


def parse_listing_html(markup: str) -> dict[str, Any]:
    """Parse already-fetched HTML; suitable for offline fixtures and unit tests."""
    sanitized = _sanitize_html(markup)
    safe_soup = BeautifulSoup(sanitized, "html.parser")
    title_element = safe_soup.select_one("h1.head-title, h1.title-detail, h1")
    safe_title = clean_text(title_element.get_text()) if title_element else ""
    if not safe_title:
        raise CafeLandError(
            "Không đọc được tiêu đề; trang CafeLand có thể đã đổi cấu trúc."
        )

    memory_session = _MemorySession(sanitized)
    detail = parse_detail_page(memory_session, f"https://{CAFELAND_HOST}/")
    if memory_session.get_count != 1:
        raise CafeLandError("Không thể phân tích trang CafeLand an toàn.")

    title = clean_text(str(detail.get("title_raw") or safe_title))
    description = clean_text(str(detail.get("description_raw") or ""))
    location = clean_text(str(detail.get("location_raw") or ""))
    price_raw = clean_text(str(detail.get("price_raw") or ""))
    area_raw = clean_text(str(detail.get("area_raw") or ""))
    raw_type = clean_text(str(detail.get("loai_bds") or ""))

    regex_data, triage_status = triage_student_rental_record(
        {"title_raw": title, "description_raw": description}
    )
    standardized_row = {
        "title_raw": title,
        "description_raw": description,
        "loai_bds": raw_type,
        "property_type_target": regex_data.get("property_type_target"),
    }
    property_type = categorize_student_property(standardized_row)
    district = extract_district(location, title)
    normalized_location = location.lower()
    outside_province = any(name in normalized_location for name in NON_HCM_PROVINCES)
    has_hcm_marker = any(
        marker in normalized_location
        for marker in ("hồ chí minh", "tp.hcm", "tphcm", "sài gòn", "hcm")
    )
    outside_hcm = outside_province or (district == "Khác" and not has_hcm_marker)

    price = parse_rental_price(price_raw)
    area = parse_area(area_raw)
    features: dict[str, Any] = {
        "dien_tich_m2": area,
        "property_type": property_type,
        "quan_huyen": district if district != "Khác" else None,
        "title_raw": title or None,
    }
    provenance: dict[str, dict[str, Any]] = {
        "dien_tich_m2": _status(area, "html"),
        "property_type": _status(property_type, "regex"),
        "quan_huyen": _status(features["quan_huyen"], "html"),
        "title_raw": _status(features["title_raw"], "html"),
        "gia_rao": _status(price, "html"),
    }

    extracted_bedrooms = to_int(regex_data.get("so_phong_ngu"))
    if extracted_bedrooms is None:
        extracted_bedrooms = to_int(detail.get("so_phong_ngu"))
    extracted_bathrooms = to_int(regex_data.get("so_toilet"))
    if extracted_bathrooms is None:
        extracted_bathrooms = to_int(detail.get("so_toilet"))
    wc_private = to_int(regex_data.get("has_wc_rieng"))
    if property_type in {"can_ho", "nha_nguyen_can"}:
        wc_private = 1
    elif wc_private is None and property_type == "phong_tro_ktx":
        wc_private = 1
    bedroom_default = {"phong_tro_ktx": 1, "can_ho": 1, "nha_nguyen_can": 2}
    toilet_default = {
        "phong_tro_ktx": 1 if wc_private == 1 else 0,
        "can_ho": 1,
        "nha_nguyen_can": 1,
    }

    if extracted_bedrooms is not None:
        features["so_phong_ngu"] = extracted_bedrooms
        provenance["so_phong_ngu"] = _status(extracted_bedrooms, "regex/html")
    elif property_type in bedroom_default:
        features["so_phong_ngu"] = bedroom_default[property_type]
        provenance["so_phong_ngu"] = _status(
            features["so_phong_ngu"], "domain_default", "Mặc định theo phân khúc."
        )
    else:
        features["so_phong_ngu"] = None
        provenance["so_phong_ngu"] = _status(None, None)

    if extracted_bathrooms is not None:
        features["so_toilet"] = extracted_bathrooms
        provenance["so_toilet"] = _status(extracted_bathrooms, "regex/html")
    elif property_type in toilet_default:
        features["so_toilet"] = toilet_default[property_type]
        provenance["so_toilet"] = _status(
            features["so_toilet"], "domain_default", "Mặc định theo phân khúc."
        )
    else:
        features["so_toilet"] = None
        provenance["so_toilet"] = _status(None, None)

    amenity_fields = {
        "has_gac_lung": (0, "has_gac_lung"),
        "has_may_lanh": (0, "has_may_lanh"),
        "is_full_furniture": (0, "is_full_furniture"),
    }
    searchable_text = f"{title} {description}".lower()
    for feature, (default, triage_key) in amenity_fields.items():
        extracted = to_int(regex_data.get(triage_key))
        value = extracted if extracted is not None else default
        features[feature] = value
        note = None
        if feature == "has_may_lanh" and extracted is not None:
            explicit_ac_terms = ("máy lạnh", "điều hòa", "máy điều hòa")
            if "ac" in searchable_text and not any(
                term in searchable_text for term in explicit_ac_terms
            ):
                note = "Regex khớp chuỗi con 'ac'; cần xác nhận thủ công."
        provenance[feature] = _status(
            value,
            "regex" if extracted is not None else "domain_default",
            note or (None if extracted is not None else "Mặc định 0."),
        )

    if property_type is None:
        wc_private = None
    provenance["has_wc_rieng"] = _status(
        wc_private,
        "regex" if regex_data.get("has_wc_rieng") is not None else (
            "domain_default" if wc_private is not None else None
        ),
        "Mặc định WC riêng theo phân khúc."
        if wc_private is not None and regex_data.get("has_wc_rieng") is None
        else None,
    )
    for field in ("gio_tu_do", "cho_nau_an"):
        extracted = to_int(regex_data.get(field))
        value = extracted if extracted is not None else (1 if property_type else None)
        provenance[field] = _status(
            value,
            "regex" if extracted is not None else (
                "domain_default" if value is not None else None
            ),
            "Mặc định 1 theo quy tắc chuẩn hóa."
            if value is not None and extracted is None
            else None,
        )

    warnings: list[dict[str, str]] = []

    def add_warning(code: str, message: str) -> None:
        warnings.append({"code": code, "message": message})

    if outside_hcm:
        add_warning("outside_hcm", "Tin đăng ngoài TP.HCM hoặc chưa xác định được quận/huyện.")
    if triage_status == "SKIP_NON_RENTAL" or property_type is None:
        add_warning(
            "skip_non_rental",
            "Loại tin không thuộc nhóm phòng trọ/KTX, căn hộ hoặc nhà nguyên căn.",
        )
    if price is None:
        add_warning("missing_price", "Không đọc được giá thuê tháng từ trang tin.")
    elif not 0.5 <= price <= 40.0:
        add_warning("price_out_of_range", "Giá rao nằm ngoài khoảng hỗ trợ 0,5–40 triệu/tháng.")
    if area is None:
        add_warning("missing_area", "Không đọc được diện tích từ trang tin.")
    elif not 5.0 <= area <= 350.0:
        add_warning("area_out_of_range", "Diện tích nằm ngoài khoảng hỗ trợ 5–350 m².")
    if district == "Khác" and not any(w["code"] == "outside_hcm" for w in warnings):
        add_warning("district_unresolved", "Không chuẩn hóa được quận/huyện TP.HCM.")

    blocked_codes = {
        "outside_hcm",
        "skip_non_rental",
        "price_out_of_range",
        "area_out_of_range",
        "district_unresolved",
    }
    auto_valuation_ready = (
        not any(item["code"] in blocked_codes for item in warnings)
        and all(features.get(key) is not None for key in FEATURE_KEYS)
    )

    return {
        "title_raw": title,
        "features": features,
        "gia_rao": price,
        "provenance": provenance,
        "listing_summary": {
            "listing_id": clean_text(str(detail.get("ma_tin") or "")) or None,
            "date_raw": clean_text(str(detail.get("date_raw") or "")) or None,
            "location_raw": location or None,
            "property_type": property_type,
        },
        "triage_status": triage_status,
        "warnings": warnings,
        "auto_valuation_ready": auto_valuation_ready,
    }


def fetch_cafeland_listing(url: str) -> dict[str, Any]:
    """Fetch one public CafeLand listing over HTTPS with no redirects or retries."""
    safe_url = _validate_url(url)
    addresses = _public_addresses()
    allowed_addresses = {
        ipaddress.ip_address(address.split("%", 1)[0]).compressed
        for address in addresses
    }
    parsed = urlsplit(safe_url)
    session = requests.Session()
    session.trust_env = False
    session.mount(
        "https://",
        _PinnedHTTPSAdapter(CAFELAND_HOST, addresses[0]),
    )
    response: requests.Response | None = None
    try:
        response = session.get(
            safe_url,
            timeout=10,
            allow_redirects=False,
            stream=True,
            headers={
                "Host": CAFELAND_HOST,
                "User-Agent": "HCMC-Rental-Analytics-Desk/1.0",
                "Accept": "text/html",
            },
        )
        if _peer_address(response) not in allowed_addresses:
            raise CafeLandError("Kết nối bị chặn vì máy chủ không khớp DNS đã xác thực.")
        if 300 <= response.status_code < 400:
            redirect = response.headers.get("Location", "")
            target = urlsplit(urljoin(safe_url, redirect)) if redirect else None
            if target and target.hostname != CAFELAND_HOST:
                raise CafeLandError("CafeLand chuyển hướng ra ngoài tên miền được cho phép.")
            raise CafeLandError("CafeLand yêu cầu chuyển hướng; không gửi yêu cầu thứ hai.")
        if response.status_code == 403:
            raise CafeLandError("CafeLand từ chối yêu cầu (403); hãy dùng nhập liệu thủ công.")
        if response.status_code != 200:
            raise CafeLandError(
                f"CafeLand trả về HTTP {response.status_code}; hãy thử nhập liệu thủ công."
            )
        content_type = response.headers.get("Content-Type", "").lower()
        if content_type and "html" not in content_type:
            raise CafeLandError("CafeLand không trả về trang HTML tin đăng.")

        chunks: list[bytes] = []
        size = 0
        for chunk in response.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue
            size += len(chunk)
            if size > MAX_HTML_BYTES:
                raise CafeLandError("Trang CafeLand vượt quá giới hạn dung lượng an toàn.")
            chunks.append(chunk)
        encoding = response.encoding or "utf-8"
        markup = b"".join(chunks).decode(encoding, errors="replace")
    except CafeLandError:
        raise
    except requests.Timeout as exc:
        raise CafeLandError("CafeLand hết thời gian chờ (10 giây); hãy nhập liệu thủ công.") from exc
    except requests.RequestException as exc:
        raise CafeLandError("Không thể tải trang CafeLand; hãy nhập liệu thủ công.") from exc
    finally:
        if response is not None:
            response.close()
        session.close()

    result = parse_listing_html(markup)
    result["source_host"] = parsed.hostname
    return result
