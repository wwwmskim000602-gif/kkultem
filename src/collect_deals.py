# -*- coding: utf-8 -*-
"""특가 수집기
소스 1) 쿠팡 골드박스 API (파트너스 키 필요, 링크에 추적 포함)
소스 2) 뽐뿌 핫딜 RSS (쿠팡/토스쇼핑 딜 필터) — 커뮤니티 검증된 딜
반환 형식(공통):
{
  "source": "goldbox" | "ppomppu",
  "vendor": "쿠팡" | "토스쇼핑",
  "title": 상품명,
  "price": "8,800원",
  "shipping": "무료배송",
  "url": 상품/게시글 URL,
  "image": 이미지 URL(있으면),
  "id": 중복제거용 고유키
}
"""
import re
import urllib.request
import xml.etree.ElementTree as ET

PPOMPPU_RSS = "http://www.ppomppu.co.kr/rss.php?id=ppomppu"
# 제목 형식 예: "[토스쇼핑] C2Y퓨어 클렌징폼 120mlX4개 (9,800원/무료배송)"
TITLE_RE = re.compile(r"^\[(?P<vendor>[^\]]+)\]\s*(?P<name>.+?)\s*\((?P<price>[^/()]+)[/／]?(?P<ship>[^()]*)\)\s*$")

TARGET_VENDORS = {"쿠팡", "coupang", "토스", "토스쇼핑"}


def _fetch(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (deal-pipeline)"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        raw = res.read()
    for enc in ("utf-8", "euc-kr", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def from_ppomppu(vendors=TARGET_VENDORS):
    """뽐뿌 핫딜 RSS에서 대상 판매처 딜만 추출"""
    xml_text = _fetch(PPOMPPU_RSS)
    root = ET.fromstring(xml_text)
    deals = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        m = TITLE_RE.match(title)
        if not m:
            continue
        vendor = m.group("vendor").strip()
        if vendor.lower() not in {v.lower() for v in vendors}:
            continue
        vendor_norm = "쿠팡" if "쿠팡" in vendor or vendor.lower() == "coupang" else "토스쇼핑"
        deals.append({
            "source": "ppomppu",
            "vendor": vendor_norm,
            "title": m.group("name").strip(),
            "price": m.group("price").strip(),
            "shipping": (m.group("ship") or "").strip() or "배송비 게시글 확인",
            "url": link,          # 게시글 링크 (쿠팡 딜이면 본문에서 상품 URL 추출 후 딥링크 변환)
            "image": "",
            "id": "ppomppu:" + (re.search(r"no=(\d+)", link).group(1) if re.search(r"no=(\d+)", link) else title),
        })
    return deals


def extract_coupang_url(post_url):
    """뽐뿌 게시글 본문에서 쿠팡 상품 URL 추출 (딥링크 변환용)"""
    try:
        html = _fetch(post_url)
    except Exception:
        return None
    m = re.search(r"https?://(?:www\.)?coupang\.com/vp/products/\d+[^\s\"'<>]*", html)
    if m:
        return m.group(0)
    m = re.search(r"https?://link\.coupang\.com/[^\s\"'<>]+", html)
    return m.group(0) if m else None


def from_goldbox(cp_client, limit=20):
    """쿠팡 골드박스 API → 공통 형식으로 변환. productUrl에 추적 포함 → 딥링크 불필요"""
    deals = []
    for p in cp_client.goldbox(limit=limit):
        price = p.get("productPrice")
        price_str = f"{int(price):,}원" if isinstance(price, (int, float)) else str(price)
        deals.append({
            "source": "goldbox",
            "vendor": "쿠팡",
            "title": p.get("productName", ""),
            "price": price_str,
            "shipping": "로켓배송" if p.get("isRocket") else "배송비 상품페이지 확인",
            "url": p.get("productUrl", ""),
            "image": p.get("productImage", ""),
            "id": "goldbox:" + str(p.get("productId", p.get("productName", ""))),
        })
    return deals


def collect(cp_client=None, goldbox_limit=20):
    """전체 수집: 골드박스(키 있을 때) + 뽐뿌 RSS"""
    deals = []
    if cp_client is not None:
        try:
            deals += from_goldbox(cp_client, limit=goldbox_limit)
        except Exception as e:
            print(f"[warn] 골드박스 수집 실패: {e}")
    try:
        deals += from_ppomppu()
    except Exception as e:
        print(f"[warn] 뽐뿌 RSS 수집 실패: {e}")
    return deals


if __name__ == "__main__":
    for d in collect():
        print(f"[{d['vendor']}/{d['source']}] {d['title']} — {d['price']} ({d['shipping']})")
