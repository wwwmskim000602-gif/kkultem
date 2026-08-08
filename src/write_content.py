# -*- coding: utf-8 -*-
"""콘텐츠 생성기 — 퍼널 구조
  스레드 = 미끼(가격오류/특가 제보 후킹, 링크 없음) → 카톡방 유입
  카톡방 = 수익(쿠팡 딥링크 / 토스 쉐어링크 + 대가성 문구)

원칙:
- 스레드 글에는 쿠팡/제휴 링크를 넣지 않는다 (미끼 역할 + 스팸/저품질 판정 회피).
- 없는 가격오류를 지어내지 않는다 → 허위·과장은 계정 제한 1순위 사유.
  실제로 확인된 낮은 가격(골드박스 등)을 "이 가격 실화?" 식으로 강하게 포장만.
- 대가성 문구(#광고/전문)는 실제 제휴 링크가 있는 '카톡방 메시지'에 붙는다.
- 오픈챗 링크는 스레드 프로필에만 (본문 반복 링크 = 스팸 판정 위험).
"""
import json
import os
import random
import urllib.request

LANDING_URL = os.environ.get("LANDING_URL", "")
DISCLOSURE_FULL = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."

# --- 스레드 미끼 후킹 (링크 없음, 카톡방 유도) ---
# 정직한 어그로: 실제 표시가격만 언급, "오류 확정/폭락" 같은 검증 안 된 단정은 금지.
# (허위·과장 = 스레드 계정 제한 1순위. 진짜 가격오류 대박은 수동 '제보글'로 따로.)
HOOKS = [
    "이 가격 실화? {title} {price}",
    "{title} 지금 {price} 떴어요",
    "{title} {price}에 담았다",
    "이거 {price}면 지금 사는 거지 — {title}",
    "장바구니 넣어둔 {title} 지금 {price}",
    "{title} {price}… 이 가격 놓치면 아까움",
]

# 카톡방으로 유입시키는 CTA (스레드 본문 마지막 줄)
CHAT_CTAS = [
    "어디서 사는지 + 이런 가격오류/특가 실시간 제보는 프로필 카톡방에서 🔔",
    "링크랑 이런 딜 계속 올라오는 곳은 프로필 카톡방 🔔 (하루에도 몇 번씩)",
    "구매처는 프로필 카톡방에 올려둠 👉 실시간 특가·가격오류 방",
    "이런 거 놓치기 싫으면 프로필 링크 카톡방으로 (제보 계속 올라와요) 🔔",
]


def threads_post(deal):
    """스레드 미끼 글 (링크 없음). 실제 딜 정보 + 카톡방 유도."""
    price = deal.get("price", "")
    hook = random.choice(HOOKS).format(title=deal["title"], price=price)
    lines = [
        hook,
        "",
        f"{deal['vendor']} · {deal['shipping']}",
        "",
        random.choice(CHAT_CTAS),
    ]
    return "\n".join(lines)[:495]


def threads_reply(deal, link=None):
    """첫 댓글 = 참여 유도(링크 없음). 댓글이 많을수록 노출↑ 이라 방 유입 재차 강조."""
    nudges = [
        "품절되기 전에 방에 구매처 올려둘게요 🔔",
        "구매처 궁금한 분들 프로필 카톡방으로 오세요 (바로 올려드림)",
        "이런 가격오류·특가 놓치기 싫으면 프로필 방 참고 👀",
    ]
    return random.choice(nudges)[:495]


def kakao_message(deal, link):
    """카톡방용 메시지 (봇 전송/수동 전송 공용)"""
    icon = "🛒" if deal["vendor"] == "쿠팡" else "💙"
    lines = [
        f"🔥 오늘의 특가",
        f"{icon} {deal['title']}",
        f"💰 {deal['price']} · {deal['shipping']}",
        f"👉 {link}",
        "⏰ 조기품절 주의!",
        "",
        "* 쿠팡 파트너스 활동으로 수수료를 제공받을 수 있습니다." if deal["vendor"] == "쿠팡"
        else "* 제휴 링크가 포함될 수 있습니다.",
    ]
    return "\n".join(lines)


def polish_with_claude(text, deal):
    """선택 기능: Claude API로 후킹 문구 다듬기 (ANTHROPIC_API_KEY 필요)"""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return text
    body = {
        "model": os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5"),
        "max_tokens": 400,
        "messages": [{
            "role": "user",
            "content": (
                "다음은 스레드(Threads)에 올릴 특가 홍보 글이야. 톤은 유지하되 더 자연스럽고 "
                "클릭하고 싶게 다듬어줘. 규칙: 500자 이내, 첫 줄의 #광고 태그 유지, 이모지 과다 금지, "
                "허위/과장 표현(최저가, 마지막 수량 등 확인 안 된 표현) 금지, 결과 텍스트만 출력.\n\n"
                f"상품: {deal['title']} / {deal['price']} / {deal['shipping']}\n\n{text}"
            ),
        }],
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            out = json.loads(res.read().decode("utf-8"))
        polished = out["content"][0]["text"].strip()
        return polished[:495] if polished else text
    except Exception as e:
        print(f"[warn] Claude 다듬기 실패(템플릿 사용): {e}")
        return text
