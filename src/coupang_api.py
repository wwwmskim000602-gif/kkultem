# -*- coding: utf-8 -*-
"""쿠팡 파트너스 오픈 API 클라이언트
- 딥링크 생성, 골드박스 특가 조회, 상품 검색, 실적 리포트
- 인증: HMAC-SHA256 (CEA) 서명
필요 환경변수: COUPANG_ACCESS_KEY, COUPANG_SECRET_KEY
"""
import hmac
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

DOMAIN = "https://api-gateway.coupang.com"
BASE = "/v2/providers/affiliate_open_api/apis/openapi/v1"


class CoupangPartners:
    def __init__(self, access_key=None, secret_key=None, sub_id=None):
        self.access_key = access_key or os.environ["COUPANG_ACCESS_KEY"]
        self.secret_key = secret_key or os.environ["COUPANG_SECRET_KEY"]
        self.sub_id = sub_id or os.environ.get("COUPANG_SUB_ID", "")

    # ---------- 서명 ----------
    def _auth_header(self, method: str, path: str, query: str = "") -> str:
        signed_date = datetime.now(timezone.utc).strftime("%y%m%d") + "T" + \
            datetime.now(timezone.utc).strftime("%H%M%S") + "Z"
        message = signed_date + method + path + query
        signature = hmac.new(
            self.secret_key.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return (
            f"CEA algorithm=HmacSHA256, access-key={self.access_key}, "
            f"signed-date={signed_date}, signature={signature}"
        )

    def _request(self, method: str, path: str, query: str = "", body=None):
        url = DOMAIN + path + ("?" + query if query else "")
        req = urllib.request.Request(url, method=method)
        req.add_header("Authorization", self._auth_header(method, path, query))
        req.add_header("Content-Type", "application/json;charset=UTF-8")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, data=data, timeout=15) as res:
                    return json.loads(res.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503) and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(f"쿠팡 API 오류 {e.code}: {e.read().decode('utf-8', 'ignore')}")

    # ---------- 딥링크 ----------
    def deeplink(self, coupang_urls, sub_id=None):
        """쿠팡 상품 URL 목록 → 파트너스 추적 단축링크로 변환"""
        path = BASE + "/deeplink"
        body = {"coupangUrls": coupang_urls}
        if sub_id or self.sub_id:
            body["subId"] = sub_id or self.sub_id
        res = self._request("POST", path, body=body)
        # 응답: rCode/rMessage/data[{originalUrl, shortenUrl, landingUrl}]
        if str(res.get("rCode")) not in ("0", "RS-0000", "None"):
            if not res.get("data"):
                raise RuntimeError(f"딥링크 실패: {res}")
        return res.get("data", [])

    # ---------- 골드박스 (오늘의 특가) ----------
    def goldbox(self, limit=20):
        """골드박스 특가 목록. 응답의 productUrl에 파트너스 추적이 포함됨.
        매일 오전 7시(KST)경 갱신."""
        path = BASE + "/products/goldbox"
        query = urllib.parse.urlencode({"limit": limit, "subId": self.sub_id}) if self.sub_id \
            else urllib.parse.urlencode({"limit": limit})
        res = self._request("GET", path, query=query)
        return res.get("data", [])

    # ---------- 상품 검색 ----------
    def search(self, keyword, limit=10):
        path = BASE + "/products/search"
        params = {"keyword": keyword, "limit": limit}
        if self.sub_id:
            params["subId"] = self.sub_id
        query = urllib.parse.urlencode(params)
        res = self._request("GET", path, query=query)
        data = res.get("data", {})
        return data.get("productData", data if isinstance(data, list) else [])

    # ---------- 실적 리포트 ----------
    def report(self, kind, start, end):
        """kind: clicks | orders | commission / 날짜 형식 YYYYMMDD (최근 90일)"""
        path = BASE + f"/reports/{kind}"
        query = urllib.parse.urlencode({"startDate": start, "endDate": end})
        res = self._request("GET", path, query=query)
        return res.get("data", [])


if __name__ == "__main__":
    import sys
    cp = CoupangPartners()
    if len(sys.argv) > 1 and sys.argv[1] == "goldbox":
        for p in cp.goldbox(limit=10):
            print(f"- {p.get('productName')} | {p.get('productPrice'):,}원 | {p.get('productUrl')}")
    elif len(sys.argv) > 2 and sys.argv[1] == "link":
        print(cp.deeplink([sys.argv[2]]))
    else:
        print("사용법: python coupang_api.py goldbox | link <쿠팡상품URL>")
