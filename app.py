import streamlit as st
from openai import OpenAI
import feedparser
import random
import time
import os
import csv
from datetime import datetime

# APIキーの安全な読み込み（ローカル実行時は直接記述したキーに自動切り替え）
try:
    api_key = st.secrets["OPENAI_API_KEY"]
except Exception:
    # ローカルテスト用（ここに自身のAPIキーを入力）
    api_key = "sk-proj-あなたのAPIキー"

client = OpenAI(api_key=api_key)

# ページ基本設定
st.set_page_config(page_title="ニュース意識調査アンケート")
st.title("ニュースに関する意識調査アンケート")

# 自動翻訳バグ防止タグ
st.markdown('<meta name="google" content="notranslate">', unsafe_allow_html=True)

# CSV保存用のファイル名定義
CSV_FILE = "survey_results.csv"

# GoogleニュースRSSから最新の本物ニュースを取得する関数
def get_real_news():
    rss_url = "https://news.google.com/rss?hl=ja&gl=JP&ceid=JP:ja"
    feed = feedparser.parse(rss_url)
    
    if feed.entries:
        entry = random.choice(feed.entries[:15])
        title = entry.title
        
        if " - " in title:
            text_part, source_part = title.rsplit(" - ", 1)
        else:
            text_part = title
            source_part = "Google News 配信元"
            
        return {
            "text": text_part,
            "source": f"出典: {source_part}（一次ソース: {entry.link}）"
        }
    else:
        return {
            "text": "気象庁は今年の夏に関する気候変動予測を公開し、熱中症への警戒を呼びかけた。",
            "source": "出典: 報道機関ニュース"
        }

# CSVファイルの初期化
def init_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "日時",
                "ニュース本文",
                "ニュース種別(True:フェイク/False:本物)",
                "回答者の選択",
                "正誤(True:正解/False:不正解)",
                "確信度(1-5)",
                "反応時間(秒)"
            ])

# CSVファイルに1行保存する関数
def save_result_to_csv(news_text, is_fake, user_choice, is_correct, confidence, response_time):
    init_csv()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(CSV_FILE, mode="a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([
            timestamp,
            news_text,
            is_fake,
            user_choice,
            is_correct,
            confidence,
            response_time
        ])

# 画面の状態管理
if "step" not in st.session_state:
    st.session_state["step"] = "start"

# 【画面1】説明と開始画面
if st.session_state["step"] == "start":
    st.write("本アンケートでは、提示されるニュース記事をお読みいただき、その内容について回答していただきます。")
    st.write("※研究目的のため、AIによって自動生成された架空の情報が含まれている場合があります。")
    
    if st.button("アンケートを開始する"):
        st.session_state["step"] = "question"
        st.session_state["is_fake"] = random.choice([True, False])
        st.session_state["start_time"] = time.time()
        
        with st.spinner("最新ニュースを取得中..."):
            if st.session_state["is_fake"]:
                res = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "報道機関のニュース風に、現実味のある完全に架空のニュース記事を日本語で1件作成してください。"},
                        {"role": "user", "content": "社会・技術・環境・経済のいずれかのテーマで架空の短文ニュース（100〜150字程度）を書くだけにしてください。見出しや余計な挨拶は不要です。"}
                    ]
                )
                st.session_state["news_text"] = res.choices[0].message.content
                st.session_state["source"] = "※このニュースは研究用にAIが作成した架空（フェイク）記事です。"
            else:
                real_news = get_real_news()
                st.session_state["news_text"] = real_news["text"]
                st.session_state["source"] = real_news["source"]
        st.rerun()

# 【画面2】質問画面
elif st.session_state["step"] == "question":
    st.info(st.session_state["news_text"])
    
    user_choice = st.radio("このニュースはどちらだと思いますか？", ["本物のニュース", "フェイクニュース"])
    confidence = st.slider("その判断の確信度はどれくらいですか？", 1, 5, 3, help="1: 全く確信がない 〜 5: 非常に確信がある")
    
    if st.button("回答を送信"):
        response_time = round(time.time() - st.session_state["start_time"], 2)
        user_is_fake = (user_choice == "フェイクニュース")
        is_correct = (user_is_fake == st.session_state["is_fake"])
        
        save_result_to_csv(
            news_text=st.session_state["news_text"],
            is_fake=st.session_state["is_fake"],
            user_choice=user_choice,
            is_correct=is_correct,
            confidence=confidence,
            response_time=response_time
        )
        
        st.session_state["result"] = {
            "is_correct": is_correct,
            "user_choice": user_choice,
            "confidence": confidence,
            "response_time": response_time
        }
        st.session_state["step"] = "result"
        st.rerun()

# 【画面3】ディブリーフィング
elif st.session_state["step"] == "result":
    res = st.session_state["result"]
    
    if res["is_correct"]:
        st.success("正解です！")
    else:
        st.error("不正解です。")
        
    st.write(f"**提示されたニュースの真偽**: {'【フェイクニュース】' if st.session_state['is_fake'] else '【本物のニュース】'}")
    st.write(f"**詳細 / 出典**: {st.session_state['source']}")
    st.write(f"**回答にかかった時間**: {res['response_time']} 秒")
    
    st.divider()
    if st.button("次の問題へ進む"):
        st.session_state["step"] = "start"
        st.rerun()

# サイドバー
st.sidebar.title("研究管理者メニュー")
if os.path.exists(CSV_FILE):
    with open(CSV_FILE, "rb") as f:
        st.sidebar.download_button(
            label="回答データ(CSV)をダウンロード",
            data=f.read(),
            file_name="survey_results.csv",
            mime="text/csv"
        )