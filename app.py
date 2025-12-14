# app.py

from flask import Flask, render_template, request, url_for
import requests 
from datetime import datetime
from config import NAVER_CLIENT_ID, NAVER_CLIENT_SECRET
import pandas as pd 
import matplotlib 
import os 
import math # 🚨 페이지 계산을 위해 math 라이브러리 추가

# =========================================================
# Mac GUI 오류 해결을 위한 Agg 백엔드 설정 (유지)
matplotlib.use('Agg') 
# =========================================================
import matplotlib.pyplot as plt 

# --- 상수 정의 ---
PAGE_SIZE = 10 # 한 페이지에 보여줄 항목 수
MAX_API_TOTAL = 1000 # 네이버 API가 최대 반환하는 총 결과 수 (최대 1000)

# --- Flask 앱 초기화 ---
app = Flask(__name__)

# --- 날짜 파싱 및 차트 생성 함수 (네이버 API 형식에 맞춰 간소화) ---

def parse_date(date_str):
    """
    네이버 API의 날짜 문자열 (RFC 1123 예: 'Wed, 23 Feb 2022 10:13:00 +0900')을 YYYY-MM-DD로 파싱합니다.
    """
    # pandas.to_datetime은 RFC 1123 형식을 잘 파싱합니다.
    try:
        dt_obj = pd.to_datetime(date_str, errors='coerce') 
        if pd.notna(dt_obj):
             return dt_obj.strftime('%Y-%m-%d')
    except:
        pass
    return None 


def generate_trend_chart(news_data, keyword):
    """뉴스 데이터를 기반으로 트렌드 차트를 생성하고 파일 경로를 반환합니다. (유지)"""
    if not news_data:
        return "No News Data"

    df = pd.DataFrame(news_data)
    # pubDate를 사용하며, 네이버 날짜 형식에 맞춰 파싱합니다.
    df['parsed_date'] = df['pubDate'].apply(parse_date) 
    df.dropna(subset=['parsed_date'], inplace=True) 
    
    if df.empty:
        return "Date Parsing Failed"

    df['parsed_date'] = pd.to_datetime(df['parsed_date'])
    daily_counts = df['parsed_date'].dt.date.value_counts().sort_index()
    
    # Matplotlib 설정 및 차트 생성 (유지)
    plt.rcParams['font.family'] = 'sans-serif'
    plt.rcParams['font.sans-serif'] = ['Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic'] 
    
    plt.figure(figsize=(10, 5))
    daily_counts.plot(kind='bar', color='#0d6efd')
    
    plt.title(f"'{keyword}' 뉴스 발행 트렌드", fontsize=14)
    plt.xlabel("날짜", fontsize=12)
    plt.ylabel("뉴스 기사 수", fontsize=12)
    plt.xticks(rotation=45, ha='right', fontsize=10)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    
    # 이미지 저장 (유지)
    static_dir = os.path.join(app.root_path, 'static')
    if not os.path.exists(static_dir):
        os.makedirs(static_dir)

    chart_filename = 'news_trend.png' 
    chart_path = os.path.join(static_dir, chart_filename)
    plt.savefig(chart_path)
    plt.close() 

    return chart_filename

# --- 뉴스 데이터 수집 함수 (페이지네이션 파라미터 추가) ---
def get_news_data(keyword, start, display):
    """네이버 뉴스 검색 API를 사용하여 결과를 가져옵니다."""
    
    if not NAVER_CLIENT_ID or not NAVER_CLIENT_SECRET:
        print("🚨 오류: 네이버 CLIENT_ID 또는 CLIENT_SECRET이 설정되지 않았습니다.")
        return [], 0 # 결과 리스트와 총 개수 0 반환
        
    url = "https://openapi.naver.com/v1/search/news.json"
    
    params = {
        "query": keyword,
        "display": display, # 한 번에 가져올 결과 수 (페이지 크기)
        "start": start,     # 시작 위치 (1부터 시작하는 페이지네이션 오프셋)
        "sort": "date"      # 최신순으로 정렬
    }
    
    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET
    }
        
    try:
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status() 
        res_json = response.json()
        
        news_list = []
        total_results = res_json.get('total', 0) # 🚨 총 검색 결과 수
        
        if 'items' in res_json:
            for item in res_json['items']:
                news_list.append({
                    'title': item.get('title'),
                    'url': item.get('link'),
                    'publisher': {'title': item.get('publisher', '출처불명')}, 
                    'pubDate': item.get('pubDate', '날짜 정보 없음'), 
                    'description': item.get('description', '')
                })
        
        print(f"네이버 API 검색 결과: {len(news_list)}건 (총 {total_results}건 중)") 
        return news_list, total_results # 결과와 총 개수를 함께 반환

    except requests.exceptions.RequestException as e:
        print(f"네이버 API 요청 오류 발생: {e}")
        return [], 0
    except Exception as e:
        print(f"데이터 처리 중 오류 발생: {e}")
        return [], 0


# --- Flask 라우트 (Route) 설정 (페이지네이션 로직 추가) ---
@app.route('/', methods=['GET', 'POST'])
def index():
    keyword = request.form.get('keyword', request.args.get('keyword', 'AI'))
    
    # 🚨 페이지네이션 처리
    page = request.args.get('page', 1, type=int)
    if page < 1:
        page = 1
        
    # 네이버 API의 시작 인덱스 (1부터 시작)
    start_index = (page - 1) * PAGE_SIZE + 1
    
    # 네이버 API는 start가 1000을 넘으면 안 됩니다.
    if start_index > MAX_API_TOTAL:
        start_index = MAX_API_TOTAL
        
    news_data = []
    total_results = 0
    chart_image_path = None 
    chart_error_message = None 
    
    print(f"--- 요청 처리: 키워드 '{keyword}', 페이지 {page} ({start_index}부터) ---") 
    
    # 2. 데이터 수집 및 차트 생성
    try:
        # 1페이지(start=1)에서만 최대 100개를 가져와 차트 생성에 사용합니다.
        # 이렇게 해야 차트 데이터가 충분히 확보됩니다.
        chart_search_start = 1
        chart_search_display = 100 
        
        # 실제 페이지에 보여줄 데이터와 총 결과 수를 가져옵니다.
        news_data, total_results = get_news_data(keyword, start_index, PAGE_SIZE) 
        
        # 🚨 차트는 100개 데이터로만 생성합니다. (오버헤드 방지)
        # 차트 생성을 위해 1페이지부터 100개의 데이터를 다시 요청합니다.
        if start_index == 1 and total_results > 0:
             chart_data, _ = get_news_data(keyword, chart_search_start, chart_search_display)
             chart_result = generate_trend_chart(chart_data, keyword)
        else:
             # 1페이지가 아니면 차트를 다시 생성할 필요가 없습니다. (시간 절약)
             chart_result = None 

        if chart_result in ["No News Data", "Date Parsing Failed"]:
            chart_error_message = chart_result
            chart_image_path = None
        elif chart_result:
            chart_image_path = chart_result
        
    except Exception as e:
        print(f"데이터 처리 중 치명적인 오류 발생: {e}")
        news_data = []
        total_results = 0

    # 3. 페이지네이션 정보 계산
    total_pages = math.ceil(total_results / PAGE_SIZE) if total_results > 0 else 0
    
    # 네이버 API가 최대 1000개까지만 반환하므로, 총 페이지도 제한합니다.
    if total_results > MAX_API_TOTAL:
        total_pages = math.ceil(MAX_API_TOTAL / PAGE_SIZE)

    # 4. HTML 템플릿 렌더링
    return render_template(
        'index.html', 
        keyword=keyword,
        news_data=news_data,
        chart_image=chart_image_path, 
        chart_error=chart_error_message, 
        results_count=total_results,
        
        # 🚨 페이지네이션 변수
        page=page,
        total_pages=total_pages,
        has_prev=page > 1,
        has_next=page < total_pages,
        prev_page=page - 1,
        next_page=page + 1,
        
        current_time=datetime.now().strftime("%Y년 %m월 %d일 %H:%M")
    )

# --- 서버 실행 (유지) ---
if __name__ == '__main__':
    if not os.path.exists(os.path.join(app.root_path, 'static')):
        os.makedirs(os.path.join(app.root_path, 'static'))
        
    app.run(debug=True)