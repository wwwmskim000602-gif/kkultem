# -*- coding: utf-8 -*-
"""Threads 공식 API 게시 모듈
- 본문 게시(텍스트/이미지) + 첫 댓글(reply)에 오픈챗 링크 자동 작성
- 장기 토큰(60일) 자동 갱신: data/threads_token.json 에 저장/갱신
필요 환경변수: THREADS_ACCESS_TOKEN (최초 1회 시드용)
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

GRAPH = "https://graph.threads.net/v1.0"
TOKEN_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "threads_token.json")


def _get(url):
    with urllib.request.urlopen(url, timeout=20) as res:
        return json.loads(res.read().decode("utf-8"))


def _post(url):
    req = urllib.request.Request(url, method="POST")
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.loads(res.read().decode("utf-8"))


# ---------- 토큰 관리 ----------
def load_token():
    """토큰 로드.
    - GitHub Actions: THREADS_ACCESS_TOKEN(Secrets)을 그대로 사용 (파일 미커밋).
    - 로컬 개발: data/threads_token.json 이 있으면 우선 사용.
    장기 토큰은 60일 유효 → 약 50일마다 `refresh` 명령으로 갱신해 Secrets를 교체하세요.
    (가이드의 '토큰 50일마다 갱신' 참고)
    """
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, encoding="utf-8") as f:
            saved = json.load(f)
        tok = saved.get("token")
        if tok:
            return tok
    tok = os.environ.get("THREADS_ACCESS_TOKEN")
    if not tok:
        raise RuntimeError("THREADS_ACCESS_TOKEN이 없습니다 (가이드의 Threads 토큰 발급 절차 참고)")
    return tok


def refresh_token(tok=None):
    """장기 토큰(60일)을 새 60일 토큰으로 갱신. 최소 24시간 지난 토큰만 갱신 가능.
    출력된 새 토큰을 GitHub Secrets(THREADS_ACCESS_TOKEN)에 덮어쓰세요."""
    tok = tok or os.environ.get("THREADS_ACCESS_TOKEN") or load_token()
    res = _get(f"https://graph.threads.net/refresh_access_token?"
               f"grant_type=th_refresh_token&access_token={tok}")
    return res["access_token"]


def exchange_short_token(short_token, app_secret):
    """단기 토큰(1시간) → 장기 토큰(60일) 교환. 최초 세팅 시 1회 사용."""
    return _get(f"https://graph.threads.net/access_token?grant_type=th_exchange_token"
                f"&client_secret={app_secret}&access_token={short_token}")


def me(token):
    return _get(f"{GRAPH}/me?fields=id,username&access_token={token}")


# ---------- 게시 ----------
def publish(token, user_id, text, image_url=None, reply_to_id=None):
    """컨테이너 생성 → 게시. 성공 시 게시물 ID 반환."""
    params = {"access_token": token, "text": text}
    if image_url:
        params["media_type"] = "IMAGE"
        params["image_url"] = image_url
    else:
        params["media_type"] = "TEXT"
    if reply_to_id:
        params["reply_to_id"] = reply_to_id
    container = _post(f"{GRAPH}/{user_id}/threads?" + urllib.parse.urlencode(params))
    creation_id = container["id"]
    time.sleep(8 if image_url else 2)  # 미디어 처리 대기
    for attempt in range(4):
        try:
            res = _post(f"{GRAPH}/{user_id}/threads_publish?" + urllib.parse.urlencode({
                "access_token": token, "creation_id": creation_id}))
            return res["id"]
        except Exception:
            if attempt == 3:
                raise
            time.sleep(10)


def post_with_reply(token, user_id, main_text, reply_text, image_url=None):
    """본문 게시 + 첫 댓글(링크/안내) 작성. (게시물ID, 댓글ID) 반환"""
    post_id = publish(token, user_id, main_text, image_url=image_url)
    time.sleep(4)
    reply_id = publish(token, user_id, reply_text, reply_to_id=post_id)
    return post_id, reply_id


if __name__ == "__main__":
    import sys
    tok = load_token()
    if len(sys.argv) > 1 and sys.argv[1] == "whoami":
        print(me(tok))
    elif len(sys.argv) > 2 and sys.argv[1] == "test":
        info = me(tok)
        pid = publish(tok, info["id"], sys.argv[2])
        print(f"게시 완료: https://www.threads.net/@{info['username']}/post/{pid}")
    elif len(sys.argv) > 3 and sys.argv[1] == "exchange":
        print(exchange_short_token(sys.argv[2], sys.argv[3]))
    elif len(sys.argv) > 1 and sys.argv[1] == "refresh":
        print("새 장기 토큰(이 값을 GitHub Secrets에 덮어쓰기):")
        print(refresh_token())
    else:
        print("사용법: python post_threads.py whoami | test \"글\" | exchange <단기토큰> <앱시크릿> | refresh")
