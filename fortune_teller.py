import os
import google.generativeai as genai
from dotenv import load_dotenv

# .env 파일에서 API 키 불러오기
load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

if not GOOGLE_API_KEY:
    raise ValueError("API 키가 설정되지 않았습니다. .env 파일을 확인해 주세요.")

# Gemini API 설정
genai.configure(api_key=GOOGLE_API_KEY)

def generate_fortune(zodiac_sign, birth_year, topic):
    """
    사용자 정보를 기반으로 운세 프롬프트를 생성하고 Gemini API를 호출합니다.
    """
    prompt = (
        f"너는 사용자의 오늘의 운세를 매우 흥미롭고 재미있게 알려주는 친절한 점술가야. "
        f"재미있는 스토리텔링 방식으로 운세를 풀어서 설명해 줘. "
        f"오늘의 운세를 궁금해하는 {birth_year}년생 {zodiac_sign}띠인 사람에게 "
        f"오늘의 총운과 함께 {topic}에 대한 운세를 자세히 알려줘. "
        f"문장은 300자 이내로 작성해 줘. "
        f"마지막에는 오늘의 행운의 색상과 행운을 가져다줄 추천 아이템 2가지를 추가해 줘. "
        f"예시: 오늘의 행운의 색상: 빨강, 추천 아이템: 붉은색 립스틱, 장미꽃"
    )

    # Gemini 모델에 프롬프트 전송
    model = genai.GenerativeModel('gemini-1.5-flash')
    response = model.generate_content(prompt)

    # 응답 내용 반환
    return response.text

if __name__ == "__main__":
    print("🔮 오늘의 운세를 알려드립니다. 🔮")
    
    # 사용자 입력 받기
    user_zodiac_sign = input("당신의 띠를 입력하세요 (예: 용띠, 쥐띠): ")
    user_birth_year = input("당신의 생년을 입력하세요 (예: 1988): ")
    user_topic = input("어떤 운세가 가장 궁금하세요? (예: 재물운, 연애운, 건강운): ")

    if not all([user_zodiac_sign, user_birth_year, user_topic]):
        print("모든 정보를 입력해야 합니다. 다시 시도해 주세요.")
    else:
        print("\n✨ 운세를 생성 중입니다. 잠시만 기다려 주세요...\n")
        try:
            fortune_text = generate_fortune(user_zodiac_sign, user_birth_year, user_topic)
            print("--- 오늘의 운세 ---")
            print(fortune_text)
            print("-----------------")
        except Exception as e:
            print(f"오류가 발생했습니다: {e}")
            print("API 키가 올바른지, 인터넷 연결 상태가 양호한지 확인해 주세요.")