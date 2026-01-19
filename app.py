# 표준 라이브러리
from datetime import datetime
from io import BytesIO

# 서드파티 라이브러리
import datetime
from io import BytesIO
import streamlit as st
import pandas as pd
import FinanceDataReader as fdr
import matplotlib.pyplot as plt
import koreanize_matplotlib
import os 
from dotenv import load_dotenv
import plotly.express as px
import plotly.graph_objects as go

load_dotenv()
my_name = os.getenv('MY_NAME')
st.header(my_name)


def get_krx_company_list() -> pd.DataFrame:
    try:
        url = 'http://kind.krx.co.kr/corpgeneral/corpList.do?method=download&searchType=13'
        df_listing = pd.read_html(url, header=0, flavor='bs4', encoding='EUC-KR')[0]
        
        # 필요한 컬럼만 추출 및 종목코드 6자리 포맷 맞추기
        df_listing = df_listing[['회사명', '종목코드']].copy()
        df_listing['종목코드'] = df_listing['종목코드'].apply(lambda x: f'{x:06}')
        return df_listing
    except Exception as e:
        st.error(f"상장사 명단을 불러오는 데 실패했습니다: {e}")
        return pd.DataFrame(columns=['회사명', '종목코드'])

def get_stock_code_by_company(company_name: str) -> str:
    # 만약 입력값이 숫자 6자리라면 그대로 반환
    if company_name.isdigit() and len(company_name) == 6:
        return company_name
    
    company_df = get_krx_company_list()
    codes = company_df[company_df['회사명'] == company_name]['종목코드'].values
    if len(codes) > 0:
        return codes[0]
    else:
        raise ValueError(f"'{company_name}'을 찾을 수 없습니다. 종목코드 6자리를 직접 입력해보세요.")

def get_top10_open_stocks():
    # KRX-MARCAP은 시가총액 순위와 함께 현재가 정보를 제공합니다.
    df_stock = fdr.StockListing('KRX-MARCAP')
    # df_stock = df_stock1.set_index('Name')
    # 시가(Open) 기준으로 내림차순 정렬 후 상위 10개 추출
    top10 = df_stock.sort_values(by='Open', ascending=False).head(10)
    top10 = top10.set_index('Name')

    return top10

#-------------사이드바----------------

today = datetime.datetime.now()
# next_year = today.year + 1
jan_1 = datetime.date(today.year, 1, 1)
dec_31 = datetime.date(today.year, 12, 31)

selected_dates = st.sidebar.date_input('조회할 날짜를 입력하세요',
        (jan_1,today),
        jan_1,
        dec_31,
        format="MM.DD.YYYY")
company_name = st.sidebar.text_input('조회할 기업을 입력하세요')
confirm_btn = st.sidebar.button('조회하기')

st.sidebar.markdown("---") # 구분선
st.sidebar.subheader("📌 주식 용어 사전")

word = {
    'Open': '장이 시작될 때 처음으로 체결된 가격', 
    'High': '해당 거래일 동안 가장 높았던 가격', 
    'Low': '해당 거래일 동안 가장 낮았던 가격',
    'Close': '장이 마감될 때의 최종 가격',
    'Change': '전일 종가 대비 변동 비율(소수점)' 
}

for k, v in word.items():
    st.sidebar.markdown(f"**{k}**: {v}")

# st.write(selected_dates)

# --- 메인 로직 ---
if confirm_btn:
    if not company_name:
        st.warning("조회할 회사 이름을 입력하세요.")
    else:
        try:
            with st.spinner('데이터를 수집하는 중...'):
                stock_code = get_stock_code_by_company(company_name)
                start_date = selected_dates[0].strftime("%Y%m%d")
                end_date = selected_dates[1].strftime("%Y%m%d")
                
                price_df = fdr.DataReader(stock_code, start_date, end_date)
                
            if price_df.empty:
                st.info("해당 기간의 주가 데이터가 없습니다.")
            else:
                st.subheader(f"[{company_name}] 주가 데이터")
                st.dataframe(price_df.tail(10), width="stretch")

                st.subheader(f"{company_name} 종가 추이")
                fig_close = px.line(price_df, 
                                    x=price_df.index, # 날짜 인덱스를 x축으로 사용
                                    y='Close', 
                                    title=f"{company_name} 종가 차트",
                                    labels={'Close': '종가', 'Date': '날짜'}) # 라벨 한글화
                st.plotly_chart(fig_close, use_container_width=True)


                # Plotly 시각화 (거래량)
                st.subheader(f"{company_name} 거래량")
                fig_volume = px.bar(price_df, 
                                    x=price_df.index, # 날짜 인덱스를 x축으로 사용
                                    y='Volume', 
                                    title=f"{company_name} 거래량 차트",
                                    labels={'Volume': '거래량', 'Date': '날짜'}, # 라벨 한글화
                                    color_discrete_sequence=['skyblue']) # 막대 색상 지정
                st.plotly_chart(fig_volume, use_container_width=True)



                fig, ax = plt.subplots(figsize=(12, 5))
                price_df['Close'].plot(ax=ax, grid=True, color='red')
                ax.set_title(f"{company_name} 종가 추이", fontsize=15)
                st.pyplot(fig)

                st.subheader(f"{company_name} 캔들 차트")
                fig_candle = go.Figure(data=[go.Candlestick(
                    x=price_df.index,
                    open=price_df['Open'],
                    high=price_df['High'],
                    low=price_df['Low'],
                    close=price_df['Close'],
                    increasing_line_color='red', # 상승봉 빨간색
                    decreasing_line_color='blue' # 하락봉 파란색
                )])
                fig_candle.update_layout(
                    title=f"{company_name} 주가 흐름 (Candlestick)",
                    xaxis_title="날짜",
                    yaxis_title="가격",
                    xaxis_rangeslider_visible=False # 하단 범위 슬라이더 제거 (깔끔하게 보이기 위함)
                )
                st.plotly_chart(fig_candle, use_container_width=True)

                # 엑셀 다운로드 기능
                output = BytesIO()
                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    price_df.to_excel(writer, index=True, sheet_name='Sheet1')
                st.download_button(
                    label="📥 엑셀 파일 다운로드",
                    data=output.getvalue(),
                    file_name=f"{company_name}_주가.xlsx",
                    mime="application/vnd.ms-excel"
                )
        except Exception as e:
            st.error(f"오류가 발생했습니다: {e}")


try:
    with st.spinner('실시간 순위를 분석 중입니다...'):
        top10_df = get_top10_open_stocks()
    # st.write(top10_df)

    # 1. 테이블로 출력
    st.subheader("📊 시가 상위 종목 리스트")
    # 필요한 컬럼(종목명, 시가, 시가총액 등)만 깔끔하게 보여줍니다.
    display_df = top10_df[['Open', 'Marcap']].copy()
    display_df.columns = ['시가(원)', '시가총액']
    
    display_df['시가(원)'] = display_df['시가(원)'].apply(lambda x: "{:,}".format(int(x)))
    display_df['시가총액'] = display_df['시가총액'].apply(lambda x: "{:,}".format(int(x)))

    st.dataframe(display_df, use_container_width=True)

    # 2. 막대 그래프로 시각화 (Plotly)
    st.subheader("📈 시가 비교 차트")
    fig_top10 = px.bar(top10_df, 
                       x=top10_df.index, 
                       y='Open', 
                       text_auto=',', # 숫자 천 단위 콤마 표시
                       title="상위 10개 종목 시가 비교",
                       labels={'Open': '가격 (원)', 'Name': '종목명'},
                       color='Open', # 가격에 따라 색상 변경
                       color_continuous_scale='Reds') # 빨간색 계열
    
    st.plotly_chart(fig_top10, use_container_width=True)

except Exception as e:
    st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")






