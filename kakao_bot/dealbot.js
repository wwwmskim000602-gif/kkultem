/**
 * 꿀템 리스트 — 카카오톡 오픈채팅 자동 전송 봇 (메신저봇R용)
 *
 * 동작 방식:
 *  1) 5분마다 GitHub 피드(feed.json)를 확인
 *  2) 새 특가가 있으면 오픈채팅방에 자동 전송 (Api.replyRoom)
 *  3) 방에서 누군가 "/특가" 를 치면 최신 특가 목록으로 즉시 응답
 *
 * ⚠️ 주의 (반드시 읽기)
 *  - 비공식 자동화라 카카오 약관 위반 소지가 있음 → 반드시 "봇 전용 부계정"으로 운영
 *  - 봇 계정이 방 알림을 최소 1회 수신한 뒤부터 replyRoom 전송 가능 (알림 켜두기)
 *  - 전송 간격을 너무 짧게 하지 말 것 (하루 3~6회 권장, 도배 금지)
 *
 * 세팅값 3개만 바꾸면 됨: FEED_URL, ROOM, INTERVAL_MIN
 */

var scriptName = "kkultem_dealbot";

// ===== 세팅 =====
var FEED_URL = "https://raw.githubusercontent.com/<깃허브아이디>/<저장소이름>/main/docs/feed.json";
var ROOM = "꿀템 리스트 🍯 실시간 특가방";  // 오픈채팅방 이름 (정확히 일치해야 함)
var INTERVAL_MIN = 5;                        // 피드 확인 주기(분)
var MAX_PER_BATCH = 2;                       // 한 번에 최대 전송 개수 (도배 방지)
// ================

var sentIds = {};   // 이미 보낸 딜 기록 (앱 재시작 시 초기화됨)
var booted = false;

function fetchFeed() {
  var body = org.jsoup.Jsoup.connect(FEED_URL)
    .ignoreContentType(true)
    .timeout(10000)
    .get().body().text();
  return JSON.parse(body);
}

function checkAndSend() {
  try {
    var feed = fetchFeed();
    var items = feed.items || [];

    // 첫 부팅 시엔 기존 딜을 전송하지 않고 '본 것'으로만 기록 (재시작 도배 방지)
    if (!booted) {
      for (var i = 0; i < items.length; i++) sentIds[items[i].id] = true;
      booted = true;
      Log.i("부팅 완료: 기존 딜 " + items.length + "건 기록");
      return;
    }

    var sent = 0;
    for (var i = items.length - 1; i >= 0; i--) {  // 오래된 것부터
      var it = items[i];
      if (sentIds[it.id]) continue;
      if (it.needs_manual_link) { sentIds[it.id] = true; continue; }  // 토스 쉐어링크 수동 건 제외
      if (sent >= MAX_PER_BATCH) break;
      Api.replyRoom(ROOM, it.kakao_text);
      sentIds[it.id] = true;
      sent++;
      java.lang.Thread.sleep(3000);
    }
    if (sent > 0) Log.i("특가 " + sent + "건 전송 완료");
  } catch (e) {
    Log.e("피드 확인 실패: " + e);
  }
}

// 주기 실행 타이머
var timer = new java.util.Timer();
timer.schedule(new java.util.TimerTask({ run: checkAndSend }), 10000, INTERVAL_MIN * 60 * 1000);

// 명령어 응답
function response(room, msg, sender, isGroupChat, replier, imageDB, packageName) {
  if (msg.trim() === "/특가" || msg.trim() === "/꿀템") {
    try {
      var feed = fetchFeed();
      var items = (feed.items || []).slice(0, 5);
      if (items.length === 0) { replier.reply("지금은 올라온 특가가 없어요 🥲"); return; }
      var out = "🍯 지금 살아있는 꿀템 리스트\n";
      for (var i = 0; i < items.length; i++) {
        out += "\n" + (i + 1) + ". " + items[i].title + "\n   💰 " + items[i].price + " → " + items[i].link + "\n";
      }
      out += "\n* 쿠팡 파트너스 활동으로 수수료를 제공받을 수 있습니다.";
      replier.reply(out);
    } catch (e) {
      replier.reply("피드를 불러오지 못했어요. 잠시 후 다시 시도해주세요.");
    }
  }
}
