# -*- coding: utf-8 -*-
"""메인 파이프라인: 수집 → 중복제거 → 딥링크 → 콘텐츠 생성 → 스레드 게시 → 카톡 피드 발행

실행:
  python src/main.py            # 전체 실행 (스레드 실제 게시)
  python src/main.py --dry-run  # 게시 없이 콘텐츠 생성까지만 (docs/feed.json 은 갱신)

산출물:
  docs/feed.json   : 카톡봇/랜딩페이지가 읽어가는 오늘의 특가 피드
  data/posted.json : 이미 처리한 딜 기록 (중복 방지)
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))

import collect_deals
import write_content

ROOT = os.path.join(os.path.dirname(__file__), "..")
POSTED_FILE = os.path.join(ROOT, "data", "posted.json")
FEED_FILE = os.path.join(ROOT, "docs", "feed.json")

MAX_POSTS_PER_RUN = int(os.environ.get("MAX_POSTS_PER_RUN", "3"))
USE_CLAUDE = bool(os.environ.get("ANTHROPIC_API_KEY"))


def load_json(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def main(dry_run=False):
    posted = load_json(POSTED_FILE, {"ids": []})
    seen = set(posted["ids"])

    # 1) 쿠팡 파트너스 클라이언트 (키 없으면 RSS만 사용)
    cp = None
    if os.environ.get("COUPANG_ACCESS_KEY"):
        from coupang_api import CoupangPartners
        cp = CoupangPartners()

    # 2) 수집 + 신규 딜 필터
    deals = collect_deals.collect(cp_client=cp)
    fresh = [d for d in deals if d["id"] not in seen]
    print(f"[info] 수집 {len(deals)}건 / 신규 {len(fresh)}건")

    # 골드박스(추적링크 보유) 우선, 그다음 뽐뿌 쿠팡, 그다음 토스
    fresh.sort(key=lambda d: (d["source"] != "goldbox", d["vendor"] != "쿠팡"))

    # 3) 링크 확보
    ready = []
    for d in fresh:
        link = None
        if d["vendor"] == "쿠팡":
            if d["source"] == "goldbox":
                link = d["url"]  # 골드박스 API 링크에는 이미 추적 포함
            elif cp is not None:
                raw = collect_deals.extract_coupang_url(d["url"])
                if raw:
                    try:
                        res = cp.deeplink([raw])
                        link = res[0]["shortenUrl"] if res else None
                    except Exception as e:
                        print(f"[warn] 딥링크 실패({d['title'][:20]}): {e}")
        else:  # 토스쇼핑: 쉐어링크는 앱에서 수동 발급 → 게시글 링크로 대체, 피드에 표시
            link = d["url"]
            d["needs_manual_link"] = True  # 토스 쉐어링크로 교체 필요 표시
        if link:
            d["link"] = link
            ready.append(d)

    picks = ready[:MAX_POSTS_PER_RUN]
    if not picks:
        print("[info] 게시할 신규 딜 없음")
        return

    # 4) 콘텐츠 생성
    feed_items = []
    for d in picks:
        main_text = write_content.threads_post(d)
        if USE_CLAUDE:
            main_text = write_content.polish_with_claude(main_text, d)
        d["threads_text"] = main_text
        d["threads_reply"] = write_content.threads_reply(d, d["link"])
        d["kakao_text"] = write_content.kakao_message(d, d["link"])

    # 5) 스레드 게시
    if not dry_run:
        import post_threads
        token = post_threads.load_token()
        uid = post_threads.me(token)["id"]
        for d in picks:
            if d.get("needs_manual_link"):
                print(f"[skip] 토스 딜은 쉐어링크 수동 발급 후 게시: {d['title'][:30]}")
                continue
            try:
                pid, _ = post_threads.post_with_reply(
                    token, uid, d["threads_text"], d["threads_reply"],
                    image_url=d.get("image") or None)
                d["threads_post_id"] = pid
                print(f"[ok] 스레드 게시: {d['title'][:30]} → {pid}")
                time.sleep(20)  # 연속 게시 간격 (자연스러운 패턴)
            except Exception as e:
                print(f"[error] 스레드 게시 실패({d['title'][:20]}): {e}")

    # 6) 카톡봇/랜딩용 피드 발행 + 기록
    now = int(time.time())
    for d in picks:
        feed_items.append({
            "id": d["id"], "ts": now, "vendor": d["vendor"], "title": d["title"],
            "price": d["price"], "shipping": d["shipping"], "link": d["link"],
            "kakao_text": d["kakao_text"],
            "threads_text": d.get("threads_text", ""),      # 수동 복붙 운영용
            "threads_reply": d.get("threads_reply", ""),
            "needs_manual_link": d.get("needs_manual_link", False),
        })
        seen.add(d["id"])

    old_feed = load_json(FEED_FILE, {"items": []})
    feed = {"updated": now, "items": (feed_items + old_feed.get("items", []))[:50]}
    save_json(FEED_FILE, feed)
    save_json(POSTED_FILE, {"ids": list(seen)[-2000:]})
    print(f"[done] 피드 {len(feed_items)}건 발행" + (" (dry-run: 스레드 게시 생략)" if dry_run else ""))


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
