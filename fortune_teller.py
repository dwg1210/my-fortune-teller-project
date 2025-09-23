import os
import google.generativeai as genai
from dotenv import load_dotenv
from datetime import datetime, timedelta
import time
import argparse
import json
import re
import requests

# .env 파일에서 API 키 불러오기
load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
KAKAO_ACCESS_TOKEN = os.getenv("KAKAO_ACCESS_TOKEN")

if not GOOGLE_API_KEY:
    raise ValueError("API 키가 설정되지 않았습니다. .env 파일을 확인해 주세요.")

# Gemini API 설정
genai.configure(api_key=GOOGLE_API_KEY)

def _strip_json_fence(text: str) -> str:
    """```json ... ``` 또는 ``` ... ``` 코드펜스를 제거합니다."""
    if text is None:
        return ""
    # 코드펜스 제거
    text = re.sub(r"^```(?:json)?\s*", "", text.strip(), flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text.strip())
    return text.strip()

def _parse_json_response(text: str) -> dict:
    """모델 응답에서 JSON을 파싱합니다."""
    cleaned = _strip_json_fence(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # 텍스트 내 첫 번째 JSON 객체 추출 시도
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        raise ValueError("모델 응답을 JSON으로 파싱할 수 없습니다.")

def _zodiac_from_year(year: int) -> str:
    """양력 연도로 12간지 띠를 계산합니다."""
    mapping = {
        4: "쥐띠",
        5: "소띠",
        6: "호랑이띠",
        7: "토끼띠",
        8: "용띠",
        9: "뱀띠",
        10: "말띠",
        11: "양띠",
        0: "원숭이띠",
        1: "닭띠",
        2: "개띠",
        3: "돼지띠",
    }
    return mapping[year % 12]

def generate_fortune(birth_date: str, topic: str) -> dict:
    """
    사용자 정보를 기반으로 운세 프롬프트를 생성하고 Gemini API를 호출합니다.
    JSON 형태로 { fortune, lucky_color, recommended_items } 반환.
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    year = datetime.strptime(birth_date, "%Y-%m-%d").year
    zodiac_sign = _zodiac_from_year(year)

    system_prompt = (
        "너는 사용자의 오늘의 운세를 재미있고 간결하게 알려주는 점술가야. "
        "반드시 JSON만 출력해. 불필요한 설명, 접두/접미 문구 없이 오직 유효한 JSON 하나만 반환해. "
        "JSON 스키마: {\"fortune\": string(<=300자), \"lucky_color\": string, \"recommended_items\": string[2]}"
    )

    user_prompt = (
        f"사용자 정보: 생일={birth_date}, 띠={zodiac_sign}, 주제={topic}, 오늘={today_str}. "
        f"오늘의 총운과 '{topic}'에 대한 운세를 간단한 스토리텔링으로 써줘. "
        f"문장은 300자 이내. 행운의 색상과 추천 아이템 2개를 포함해. "
        f"결과는 위 JSON 스키마로만 출력해."
    )

    model = genai.GenerativeModel('gemini-1.5-flash')
    response = model.generate_content([system_prompt, user_prompt])
    data = _parse_json_response(response.text)

    # 필드 보정
    fortune = data.get("fortune", "")
    lucky_color = data.get("lucky_color", "")
    recommended_items = data.get("recommended_items", [])
    if not isinstance(recommended_items, list):
        recommended_items = [str(recommended_items)]
    # 길이 2로 보정
    if len(recommended_items) < 2:
        recommended_items = (recommended_items + ["행운 부적", "작은 노트"])[:2]

    return {
        "fortune": str(fortune).strip(),
        "lucky_color": str(lucky_color).strip(),
        "recommended_items": [str(x).strip() for x in recommended_items[:2]],
    }

def send_kakao_message(text: str) -> None:
    """카카오톡 나에게 보내기 API로 텍스트 메시지를 보냅니다.
    KAKAO_ACCESS_TOKEN 이 .env 에 있어야 합니다.
    참고: 토큰 만료 시 갱신 필요.
    """
    if not KAKAO_ACCESS_TOKEN:
        raise ValueError("KAKAO_ACCESS_TOKEN 이 설정되지 않았습니다. .env를 확인하세요.")

    url = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
    headers = {"Authorization": f"Bearer {KAKAO_ACCESS_TOKEN}"}
    template_object = {
        "object_type": "text",
        "text": text,
        "link": {"web_url": "https://www.kakaocorp.com"},
        "button_title": "확인"
    }
    resp = requests.post(url, headers=headers, data={"template_object": json.dumps(template_object)})
    if not resp.ok:
        raise RuntimeError(f"카카오톡 전송 실패: {resp.status_code} {resp.text}")

def format_report(result: dict) -> str:
    items_str = ", ".join(result.get("recommended_items", []))
    return (
        "--- 오늘의 운세 ---\n"
        f"{result.get('fortune', '')}\n\n"
        f"오늘의 행운의 색상: {result.get('lucky_color', '')}\n"
        f"추천 아이템: {items_str}\n"
        "-----------------"
    )

def run_once(birth_date: str, topic: str, send_kakao: bool) -> None:
    print("\n✨ 운세를 생성 중입니다. 잠시만 기다려 주세요...\n")
    result = generate_fortune(birth_date, topic)
    report_text = format_report(result)
    print(report_text)
    if send_kakao:
        try:
            send_kakao_message(report_text)
            print("카카오톡으로 알림을 전송했습니다.")
        except Exception as e:
            print(f"카카오톡 전송 오류: {e}")

def sleep_until_next(time_str: str) -> None:
    """HH:MM 로 지정된 다음 로컬 시각까지 대기."""
    now = datetime.now()
    target_hour, target_minute = map(int, time_str.split(":"))
    target = now.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    delta = (target - now).total_seconds()
    print(f"다음 실행 예정 시각: {target.strftime('%Y-%m-%d %H:%M:%S')} (약 {int(delta)}초 후)")
    time.sleep(delta)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="오늘의 운세 생성기 (Gemini + KakaoTalk)")
    parser.add_argument("--birthdate", type=str, help="생년월일 YYYY-MM-DD")
    parser.add_argument("--topic", type=str, help="운세 주제 (예: 재물운, 연애운, 건강운)")
    parser.add_argument("--auto-report", action="store_true", help="대화 없이 한 번만 자동 보고")
    parser.add_argument("--schedule", type=str, help="매일 실행할 시각 HH:MM (로컬)")
    parser.add_argument("--kakao", action="store_true", help="카카오톡으로 결과 전송")
    args = parser.parse_args()

    if args.auto_report or args.schedule:
        bdate = args.birthdate or os.getenv("USER_BIRTHDATE")
        topic = args.topic or os.getenv("USER_TOPIC", "총운")
        if not all([bdate, topic]):
            raise SystemExit("--auto-report/--schedule 사용 시 생년월일/주제를 인자로 주거나 .env에 USER_BIRTHDATE, USER_TOPIC을 설정하세요.")
        # 날짜 형식 검증
        try:
            datetime.strptime(bdate, "%Y-%m-%d")
        except ValueError:
            raise SystemExit("생년월일 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력해 주세요.")

        if args.schedule:
            print("🔔 일일 스케줄 모드로 실행됩니다. 중지하려면 Ctrl+C.")
            while True:
                sleep_until_next(args.schedule)
                try:
                    run_once(bdate, topic, send_kakao=args.kakao)
                except Exception as e:
                    print(f"오류가 발생했습니다: {e}")
        else:
            try:
                run_once(bdate, topic, send_kakao=args.kakao)
            except Exception as e:
                print(f"오류가 발생했습니다: {e}")
                print("API 키가 올바른지, 인터넷 연결 상태가 양호한지 확인해 주세요.")
    else:
        print("🔮 오늘의 운세를 알려드립니다. 🔮")
        # 사용자 입력 받기
        user_birth_date = input("당신의 생년월일을 입력하세요 (예: 1988-05-21): ")
        user_topic = input("어떤 운세가 가장 궁금하세요? (예: 재물운, 연애운, 건강운): ")

        if not all([user_birth_date, user_topic]):
            print("모든 정보를 입력해야 합니다. 다시 시도해 주세요.")
        else:
            # 생년월일 형식 검증
            try:
                datetime.strptime(user_birth_date, "%Y-%m-%d")
            except ValueError:
                print("생년월일 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력해 주세요.")
                raise SystemExit(1)

            print("\n✨ 운세를 생성 중입니다. 잠시만 기다려 주세요...\n")
            try:
                result = generate_fortune(user_birth_date, user_topic)
                print(format_report(result))
            except Exception as e:
                print(f"오류가 발생했습니다: {e}")
                print("API 키가 올바른지, 인터넷 연결 상태가 양호한지 확인해 주세요.")