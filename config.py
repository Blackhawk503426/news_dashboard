# config.py

import os
from dotenv import load_dotenv

# .env 파일에 있는 변수들을 시스템 환경 변수로 로드합니다.
load_dotenv()

# 환경 변수에서 네이버 키를 가져옵니다.
NAVER_CLIENT_ID = os.environ.get('NAVER_CLIENT_ID') 
NAVER_CLIENT_SECRET = os.environ.get('NAVER_CLIENT_SECRET')