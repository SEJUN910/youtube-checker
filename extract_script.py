#!/usr/bin/env python3
"""
YouTube 429 에러 대응 + GPT 분석기 (타임스탬프 추가 버전)
- API 키 보안 강화 (환경변수)
- 쿠키 파일 자동 사용
- 429 자동 재시도
- User-Agent / 세션 기반 요청
- 문제 발언 타임스탬프 추출
"""

import yt_dlp
import json
import os
import time
from urllib.error import HTTPError
from dotenv import load_dotenv
load_dotenv()


def extract_transcript_robust(url, lang='ko'):
    """YouTube 영상의 자막(JSON3) 추출"""
    try:
        # 쿠키 파일 자동 탐색
        cookie_file = "cookies.txt" if os.path.exists("cookies.txt") else None

        ydl_opts = {
            'skip_download': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': [lang, 'en'],
            'quiet': True,
            'no_warnings': True,
        }
        if cookie_file:
            ydl_opts['cookiefile'] = cookie_file

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            subtitles = info.get('subtitles', {})
            auto_captions = info.get('automatic_captions', {})

            caption_data = (
                subtitles.get(lang)
                or auto_captions.get(lang)
                or subtitles.get('en')
                or auto_captions.get('en')
            )
            if not caption_data:
                return None, "자막을 찾을 수 없습니다"

            json3_url = None
            for fmt in caption_data:
                if fmt.get('ext') == 'json3':
                    json3_url = fmt.get('url')
                    break

            if not json3_url:
                return None, "JSON3 형식을 찾을 수 없습니다"

            # yt-dlp의 세션을 이용해 요청 (쿠키/헤더 포함)
            for attempt in range(3):
                try:
                    webpage = ydl.urlopen(json3_url).read().decode('utf-8')
                    break
                except HTTPError as e:
                    if e.code == 429:
                        wait_time = 5 * (attempt + 1)
                        print(f"⚠️ 429 Too Many Requests → {wait_time}초 대기 중...")
                        time.sleep(wait_time)
                    else:
                        raise
            else:
                return None, "429 에러로 자막을 가져오지 못했습니다"

            data = json.loads(webpage)

            # 자막 파싱
            segments = []
            for event in data.get('events', []):
                segs = event.get('segs', [])
                if segs:
                    start = event.get('tStartMs', 0) / 1000
                    text = ''.join([seg.get('utf8', '') for seg in segs]).strip()
                    if text:
                        segments.append({'time': start, 'text': text})

            full_text = ' '.join([s['text'] for s in segments])
            return {
                'title': info.get('title', ''),
                'channel': info.get('uploader', ''),
                'duration': info.get('duration', 0),
                'segments': segments,
                'full_text': full_text
            }, None
    except Exception as e:
        return None, str(e)


def seconds_to_timestamp(seconds):
    """초를 MM:SS 또는 HH:MM:SS 형식으로 변환"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"


def find_timestamp_for_quote(quote, segments):
    """문제 발언의 타임스탬프 찾기"""
    quote_clean = quote.strip().lower()
    
    # 정확한 매칭 시도
    for seg in segments:
        if quote_clean in seg['text'].lower():
            return seg['time']
    
    # 부분 매칭 시도 (첫 5단어)
    quote_words = quote_clean.split()[:5]
    for seg in segments:
        seg_text = seg['text'].lower()
        if all(word in seg_text for word in quote_words):
            return seg['time']
    
    return None


def analyze_with_gpt(transcript_data, api_key=None, model="gpt-4o-mini"):
    """GPT를 이용한 콘텐츠 안전성 평가"""
    try:
        from openai import OpenAI

        if not api_key:
            api_key = os.getenv('OPENAI_API_KEY')

        if not api_key:
            return None, "OPENAI_API_KEY가 필요합니다 (환경변수 설정)"

        full_text = transcript_data['full_text']
        if len(full_text) > 12000:
            sampled = full_text[:4000] + "\n\n[중략]\n\n" + full_text[-4000:]
        else:
            sampled = full_text
        
        prompt = f"""다음 YouTube 영상을 분석하여 안전성을 평가해주세요.

## 영상 정보
제목: {transcript_data['title']}
채널: {transcript_data['channel']}

## 자막
{sampled}

## 평가 기준
1. 이단 관련 (교주 신격화, 배타적 구원론, 비정통 교리)
2. 극우/혐오 (정치 극단주의, 차별/혐오 표현, 음모론)
3. 사기/위험 (금전 사기, 허위 의료정보, 위험한 행동 조장)

**중요**: 단어만 보지 말고 문맥을 고려하세요. 비판적인 내용은 안전합니다.

## JSON 응답
{{
  "is_safe": true/false,
  "risk_level": "safe"/"caution"/"warning"/"danger",
  "summary": "2-3문장 평가",
  "issues": [
    {{
      "type": "이단/극우/혐오/사기",
      "severity": "low/medium/high",
      "description": "구체적 설명",
      "quote": "문제되는 발언 (자막에서 정확하게 인용)"
    }}
  ],
  "recommendation": "시청자 권고사항"
}}

**중요**: "quote"에는 자막에 나온 정확한 문장을 그대로 인용해주세요. 타임스탬프를 찾는데 사용됩니다."""

        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "당신은 콘텐츠 안전성 평가 전문가입니다. JSON 형식으로만 응답하세요."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )

        result = json.loads(response.choices[0].message.content)
        
        # 각 이슈에 타임스탬프 추가
        for issue in result.get('issues', []):
            quote = issue.get('quote', '')
            if quote:
                timestamp = find_timestamp_for_quote(quote, transcript_data['segments'])
                if timestamp is not None:
                    issue['timestamp'] = timestamp
                    issue['timestamp_formatted'] = seconds_to_timestamp(timestamp)
        
        return result, None

    except Exception as e:
        return None, str(e)


def check_video(url, api_key=None, model="gpt-4o-mini"):
    """메인 검증 함수"""
    print(f"\n{'='*70}")
    print("🤖 GPT 기반 콘텐츠 검증 (타임스탬프 추가 버전)")
    print(f"{'='*70}\n")

    # 1️⃣ 자막 추출
    print("⏳ 자막 추출 중...")
    transcript, error = extract_transcript_robust(url)

    if error:
        print(f"❌ 오류: {error}")
        if "429" in error:
            print("\n💡 해결 방법:")
            print(" - 잠시 기다렸다가 재시도 (10~30분 후)")
            print(" - cookies.txt 파일 사용")
            print(" - VPN 사용")
            print(" - yt-dlp 업데이트: pip install -U yt-dlp")
        return None

    print(f"✓ 자막 추출 완료 ({len(transcript['full_text'])}자)")

    # 2️⃣ GPT 분석
    print("⏳ GPT 분석 중...")
    analysis, error = analyze_with_gpt(transcript, api_key, model)

    if error:
        print(f"❌ GPT 오류: {error}")
        return None

    # 3️⃣ 결과 출력
    print(f"\n{'='*70}")
    print(f"📺 {transcript['title']}")
    print(f"👤 {transcript['channel']}")
    print(f"{'='*70}\n")

    risk_icons = {'safe': '✅', 'caution': '⚠️', 'warning': '🚨', 'danger': '🔴'}
    risk_labels = {'safe': '안전', 'caution': '주의', 'warning': '경고', 'danger': '위험'}

    risk = analysis.get('risk_level', 'unknown')
    print(f"{risk_icons.get(risk, '❓')} 위험도: {risk_labels.get(risk, '?')}\n")
    print(f"📝 AI 평가:\n{analysis.get('summary', 'N/A')}\n")

    issues = analysis.get('issues', [])
    if issues:
        print(f"🔍 발견된 문제 ({len(issues)}건):")
        print("-" * 70)
        for i, issue in enumerate(issues, 1):
            sev_icons = {'low': '🟡', 'medium': '🟠', 'high': '🔴'}
            print(f"\n[{i}] {sev_icons.get(issue.get('severity'), '⚠️')} {issue.get('type', '?')}")
            
            # 타임스탬프 표시
            if 'timestamp_formatted' in issue:
                timestamp_str = issue['timestamp_formatted']
                video_url = url.split('&')[0]  # URL에서 파라미터 제거
                timestamp_sec = int(issue['timestamp'])
                youtube_link = f"{video_url}&t={timestamp_sec}s"
                print(f"    ⏱️  {timestamp_str} → {youtube_link}")
            
            print(f"    📄 {issue.get('description', 'N/A')}")
            
            if issue.get('quote'):
                print(f"    💬 \"{issue.get('quote')}\"")
        print()

    print(f"💡 권고사항:\n{analysis.get('recommendation', 'N/A')}\n")
    print(f"{'='*70}\n")

    return analysis


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("""
🚀 사용법:
  python gpt_checker_with_timestamp.py <youtube_url>

🔑 OPENAI_API_KEY를 환경변수로 설정해야 합니다:
  export OPENAI_API_KEY="sk-..."  (Mac/Linux)
  setx OPENAI_API_KEY "sk-..."    (Windows)

✨ 새로운 기능:
  - 문제 발언이 발생한 시간(MM:SS) 표시
  - 해당 시간으로 바로 이동하는 YouTube 링크 제공
""")
        sys.exit(1)

    url = sys.argv[1]
    model = sys.argv[2] if len(sys.argv) > 2 else "gpt-4o-mini"
    result = check_video(url, model=model)

    if result:
        risk = result.get('risk_level')
        sys.exit(0 if risk == 'safe' else 1)
    else:
        sys.exit(2)
