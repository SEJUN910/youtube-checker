# YouTube Checker

YouTube 영상의 콘텐츠 안전성을 GPT로 분석하는 도구입니다.

## 주요 기능

- YouTube 자막 자동 추출
- GPT를 이용한 콘텐츠 안전성 평가 (이단, 극우, 혐오, 사기 등)
- 문제 발언의 타임스탬프 자동 추출
- YouTube 429 에러 자동 대응

## 설치 방법

### 1. 필수 프로그램 설치
- Python 3.7 이상
- Chrome 브라우저

### 2. Python 패키지 설치
```bash
pip install yt-dlp openai python-dotenv selenium webdriver-manager
```

## 사용 방법

### 1단계: YouTube 쿠키 추출

YouTube 429 에러를 방지하기 위해 쿠키가 필요합니다.

```bash
python extract_cookies.py
```

실행 후:
1. Chrome 브라우저가 자동으로 열립니다
2. YouTube에 로그인합니다
3. 터미널로 돌아와 Enter 키를 누릅니다
4. `cookies.txt` 파일이 생성됩니다

### 2단계: API 키 설정

프로젝트 폴더에 `.env` 파일을 만들고 OpenAI API 키를 추가합니다:

```
OPENAI_API_KEY=sk-your-api-key-here
```

### 3단계: 영상 분석

```bash
python extract_script.py <youtube_url>
```

예시:
```bash
python extract_script.py https://www.youtube.com/watch?v=dQw4w9WgXcQ
```

## 출력 결과

분석 결과는 다음 정보를 포함합니다:

- **위험도**: safe / caution / warning / danger
- **AI 평가**: 전체적인 콘텐츠 평가
- **발견된 문제**: 구체적인 문제점과 심각도
- **타임스탬프**: 문제 발언이 발생한 시간
- **권고사항**: 시청자를 위한 권장 사항

## 보안 주의사항

⚠️ **중요**: 다음 파일들은 절대 공유하거나 GitHub에 업로드하지 마세요:
- `cookies.txt` - YouTube 로그인 쿠키
- `.env` - OpenAI API 키

이 파일들은 `.gitignore`에 자동으로 추가되어 있습니다.

## 문제 해결

### 429 Too Many Requests 에러
- `cookies.txt` 파일이 있는지 확인
- 10~30분 후 재시도
- VPN 사용 고려
- yt-dlp 업데이트: `pip install -U yt-dlp`

### ChromeDriver 에러
- Chrome 브라우저를 최신 버전으로 업데이트
- 패키지 재설치: `pip install --upgrade selenium webdriver-manager`

## 라이선스

MIT License
