import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import feedparser
import random
import time
import os
import csv
import uuid
import re
from datetime import datetime

# ==========================================
# ★設定項目（必要に応じて変更してください）
# ==========================================
LOCAL_API_KEY = "sk-proj-dummy"
SURVEY_PASSCODE = "2026"       # 参加者用の合言葉（配布資料に記載する番号）
ADMIN_PASSWORD = "0512"   # 管理者用のCSVダウンロードパスワード
# ==========================================

try:
    api_key = st.secrets["OPENAI_API_KEY"]
except Exception:
    api_key = LOCAL_API_KEY

client = OpenAI(api_key=api_key.strip())

# ページ基本設定
st.set_page_config(
    page_title="ニュース記事の信頼性に関するアンケート",
    layout="centered"
)

# 自動翻訳バグ防止
st.markdown('<meta name="google" content="notranslate">', unsafe_allow_html=True)

# 白背景・黒文字・スマホ最適化・管理者メニュー視認性向上CSS
st.markdown("""
<style>
    /* 全体の背景を明るいグレー白に設定 */
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #F1F5F9 !important;
        color: #0F172A !important;
    }
    /* 左上のサイドバー開閉ボタン（>>）が背景に溶け込まないようハッキリ表示 */
    [data-testid="collapsedControl"] {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border: 1px solid #94A3B8 !important;
        border-radius: 6px !important;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1) !important;
    }
    [data-testid="collapsedControl"] svg {
        fill: #0F172A !important;
        color: #0F172A !important;
    }
    /* サイドバー（研究管理者メニュー）内のデザインも白基調・黒文字に統一 */
    [data-testid="stSidebar"] {
        background-color: #FFFFFF !important;
        border-right: 1px solid #CBD5E1 !important;
    }
    [data-testid="stSidebar"] * {
        color: #0F172A !important;
    }
    /* タイトルデザイン */
    h1 {
        font-size: 1.4rem !important;
        font-weight: 800 !important;
        color: #0F172A !important;
        padding-bottom: 0.4rem !important;
        border-bottom: 3px solid #2563EB !important;
        margin-bottom: 1rem !important;
    }
    /* ニュース記事カード */
    .news-card {
        background-color: #FFFFFF !important;
        border: 1px solid #CBD5E1 !important;
        border-left: 6px solid #2563EB !important;
        border-radius: 10px !important;
        padding: 20px 18px !important;
        margin: 12px 0 20px 0 !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08) !important;
    }
    .news-badge {
        display: inline-block !important;
        background-color: #2563EB !important;
        color: #FFFFFF !important;
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        padding: 3px 10px !important;
        border-radius: 4px !important;
        margin-bottom: 10px !important;
    }
    .news-headline {
        font-size: 1.15rem !important;
        font-weight: 800 !important;
        color: #0F172A !important;
        line-height: 1.45 !important;
        margin-bottom: 12px !important;
    }
    .news-body {
        font-size: 1.0rem !important;
        font-weight: 400 !important;
        color: #1E293B !important;
        line-height: 1.75 !important;
    }
    /* 回答フォーム枠 */
    [data-testid="stForm"] {
        background-color: #FFFFFF !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 10px !important;
        padding: 18px !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05) !important;
    }
    /* フォーム内の質問文・選択肢ラベルをすべてくっきり濃い黒に強制 */
    [data-testid="stForm"] p,
    [data-testid="stForm"] label,
    [data-testid="stForm"] span,
    .stMarkdown p {
        color: #0F172A !important;
    }
    /* ラジオボタンの各選択肢カード */
    div[role="radiogroup"] > label {
        background-color: #F8FAFC !important;
        border: 1px solid #94A3B8 !important;
        border-radius: 8px !important;
        padding: 12px 14px !important;
        margin-bottom: 8px !important;
        width: 100% !important;
    }
    div[role="radiogroup"] > label p {
        color: #0F172A !important;
        font-weight: 600 !important;
    }
    /* 入力欄（テキストエリア・パスワード欄）：白背景・黒文字・サイズ変更不可に固定 */
    [data-testid="stTextArea"] div[data-baseweb="textarea"],
    [data-testid="stTextArea"] div[data-baseweb="base-input"],
    [data-testid="stTextInput"] div[data-baseweb="input"],
    [data-testid="stTextInput"] div[data-baseweb="base-input"] {
        background-color: #FFFFFF !important;
        border: 1px solid #94A3B8 !important;
    }
    [data-testid="stTextArea"] textarea,
    [data-testid="stTextInput"] input {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        caret-color: #0F172A !important;
        resize: none !important;
    }
    [data-testid="stTextArea"] textarea::placeholder,
    [data-testid="stTextInput"] input::placeholder {
        color: #64748B !important;
    }
    /* ボタンとボタン内の文字を「青背景＋真っ白文字」に固定 */
    .stButton > button,
    [data-testid="stFormSubmitButton"] > button,
    [data-testid="stDownloadButton"] > button {
        width: 100% !important;
        background-color: #2563EB !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.75rem 1rem !important;
    }
    .stButton > button *,
    [data-testid="stFormSubmitButton"] > button *,
    [data-testid="stDownloadButton"] > button * {
        color: #FFFFFF !important;
        font-weight: 700 !important;
        font-size: 1.05rem !important;
    }
    .stButton > button:hover,
    [data-testid="stFormSubmitButton"] > button:hover,
    [data-testid="stDownloadButton"] > button:hover {
        background-color: #1D4ED8 !important;
    }
</style>
""", unsafe_allow_html=True)

CSV_FILE = "survey_results.csv"
TOTAL_QUESTIONS = 10

NEW_CSV_HEADER = [
    "回答日時",
    "回答者ID",
    "問題番号",
    "記事種別",
    "信頼スコア(1-5)",
    "評価ラベル",
    "判断の理由",
    "反応時間(秒)",
    "ニュース見出し",
    "ニュース本文"
]

EXCLUDE_KEYWORDS = [
    "地震", "震度", "津波", "速報", "死去", "訃報", "亡くな", "死亡",
    "事故", "衝突", "火災", "火事", "逮捕", "容疑", "殺人", "事件",
    "結婚", "離婚", "熱愛", "妊娠", "出産", "天気予報", "気象情報"
]

def scroll_to_top(trigger_id):
    js = f"""
    <script>
        // trigger: {trigger_id}
        function scrollAllToTop() {{
            try {{
                const doc = window.parent.document;
                doc.querySelectorAll('*').forEach(el => {{
                    if (el.scrollTop > 0) {{
                        el.scrollTop = 0;
                    }}
                }});
                const titleEl = doc.querySelector('h1');
                if (titleEl) {{
                    titleEl.scrollIntoView({{ behavior: 'instant', block: 'start' }});
                }}
                window.parent.scrollTo(0, 0);
            }} catch (e) {{
                console.log(e);
            }}
        }}
        scrollAllToTop();
        setTimeout(scrollAllToTop, 100);
        setTimeout(scrollAllToTop, 300);
        setTimeout(scrollAllToTop, 600);
    </script>
    """
    components.html(js, height=0, width=0)

def clean_html(raw_html):
    cleanr = re.compile('<.*?>')
    return re.sub(cleanr, '', raw_html).strip()

def get_real_news():
    rss_urls = [
        "https://www3.nhk.or.jp/rss/news/cat0.xml",
        "https://www3.nhk.or.jp/rss/news/cat5.xml",
        "https://www3.nhk.or.jp/rss/news/cat3.xml"
    ]
    
    valid_entries = []
    for url in rss_urls:
        feed = feedparser.parse(url)
        for entry in feed.entries:
            title = entry.get("title", "").strip()
            summary = clean_html(entry.get("summary", entry.get("description", "")))
            
            full_check_text = title + summary
            if any(kw in full_check_text for kw in EXCLUDE_KEYWORDS):
                continue
            
            if len(summary) >= 60:
                valid_entries.append({
                    "headline": title,
                    "body": summary,
                    "link": entry.get("link", "")
                })
    
    if valid_entries:
        chosen = random.choice(valid_entries)
        return {
            "headline": chosen["headline"],
            "body": chosen["body"],
            "source": f"出典: NHKニュース（{chosen['link']}）"
        }
    else:
        return {
            "headline": "国内の再生可能エネルギー導入比率、過去最高を更新",
            "body": "経済産業省は昨年度の電源構成に関する調査結果を公表し、太陽光や風力などの再生可能エネルギーが全体の25％を超えたと発表した。今後は送電網の増強や蓄電池の導入支援を強化し、さらなる普及を目指す方針だ。",
            "source": "出典: 報道機関ニュース"
        }

def init_csv():
    need_new_file = False
    if not os.path.exists(CSV_FILE):
        need_new_file = True
    else:
        try:
            with open(CSV_FILE, mode="r", encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                first_row = next(reader, [])
                if first_row != NEW_CSV_HEADER:
                    need_new_file = True
        except Exception:
            need_new_file = True

    if need_new_file:
        if os.path.exists(CSV_FILE):
            backup_name = f"survey_results_old_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            os.rename(CSV_FILE, backup_name)
        with open(CSV_FILE, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(NEW_CSV_HEADER)

def save_all_results_to_csv(answers_list):
    init_csv()
    submit_timestamp = datetime.now().strftime("%Y/%m/%d %H:%M")

    with open(CSV_FILE, mode="a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        for ans in answers_list:
            writer.writerow([
                submit_timestamp,
                ans["participant_id"],
                ans["q_num"],
                ans["article_type"],
                ans["score_num"],
                ans["score_label"],
                ans["clean_reason"],
                ans["response_time"],
                ans["clean_headline"],
                ans["clean_body"]
            ])

def generate_next_news():
    st.session_state["is_fake"] = random.choice([True, False])
    st.session_state["start_time"] = time.time()
    
    if st.session_state["is_fake"]:
        res = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "あなたは日本の大手報道機関の記者です。社会・経済・科学技術・環境・生活のいずれかのテーマで、"
                        "現実味のある完全に架空のニュース記事を日本語で1件作成してください。"
                        "地震・事件・事故・訃報・結婚などの速報系は避け、調査報告・新技術・政策・企業動向などの記事にしてください。"
                    )
                },
                {
                    "role": "user",
                    "content": (
                        "1行目に『見出し（25〜35文字程度・【】は不要）』を書き、改行を1つ入れて2行目に『本文（120〜160文字程度・2〜3文の報道調）』を書いてください。\n"
                        "見出しと本文の2段落のみ出力し、余計なラベルや挨拶は一切書かないでください。"
                    )
                }
            ]
        )
        raw_text = res.choices[0].message.content.strip()
        lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
        if len(lines) >= 2:
            headline = lines[0].replace("【", "").replace("】", "")
            body = " ".join(lines[1:])
        else:
            headline = "国内の最新技術動向に関する調査報告が公表"
            body = raw_text
            
        st.session_state["news_headline"] = headline
        st.session_state["news_body"] = body
    else:
        real_news = get_real_news()
        st.session_state["news_headline"] = real_news["headline"]
        st.session_state["news_body"] = real_news["body"]

# ==========================================
# サイドバー（管理者用・パスワード保護付き）
# ==========================================
st.sidebar.title("研究管理者メニュー")
init_csv()
admin_input = st.sidebar.text_input("管理者パスワード", type="password", key="admin_pw_input")

if admin_input == ADMIN_PASSWORD:
    st.sidebar.success("管理者認証済み")
    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, "rb") as f:
            st.sidebar.download_button(
                label="📥 回答データ(CSV)をダウンロード",
                data=f.read(),
                file_name=f"survey_results_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv"
            )
elif admin_input != "":
    st.sidebar.error("パスワードが違います")

# ==========================================
# メイン画面タイトル
# ==========================================
st.title("ニュース記事の信頼性に関するアンケート")

# ==========================================
# 【画面0】参加者用の合言葉（調査パスコード）認証画面
# ==========================================
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

if not st.session_state["authenticated"]:
    st.markdown("""
    <div class="news-card">
        <div class="news-headline" style="font-size:1.05rem;">アクセス認証</div>
        <div class="news-body">
            本アンケートは調査対象者限定です。<br>
            案内資料に記載されている <b>調査パスコード</b> を入力して進んでください。
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    with st.form("auth_form"):
        passcode_input = st.text_input("調査パスコード", placeholder="例：1111")
        auth_submitted = st.form_submit_button("認証して進む ➔")
        if auth_submitted:
            if passcode_input.strip() == SURVEY_PASSCODE:
                st.session_state["authenticated"] = True
                st.session_state["need_scroll_top"] = True
                st.rerun()
            else:
                st.error("⚠️ パスコードが正しくありません。案内資料をご確認ください。")
    st.stop()

# ==========================================
# 認証後のアンケート画面進行管理
# ==========================================
if "step" not in st.session_state:
    st.session_state["step"] = "start"

if st.session_state.get("need_scroll_top", False):
    scroll_to_top(f"{st.session_state['step']}_{st.session_state.get('q_num', 0)}_{time.time()}")
    st.session_state["need_scroll_top"] = False

# 【画面1】説明と開始画面
if st.session_state["step"] == "start":
    st.markdown("""
    <div class="news-card">
        <div class="news-headline" style="font-size:1.05rem;">ご協力のお願い</div>
        <div class="news-body">
            本アンケートでは、提示される <b>全10件のニュース記事</b> を順番にお読みいただき、それぞれの内容がどの程度 <b>信頼できると感じるか</b> についてご回答いただきます。<br><br>
            ・所要時間の目安：3〜5分程度<br>
            ・すべての項目が回答必須となります
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    if st.button("アンケートを開始する"):
        st.session_state["participant_id"] = str(uuid.uuid4())[:8]
        st.session_state["q_num"] = 1
        st.session_state["answers"] = []
        st.session_state["step"] = "question"
        st.session_state["need_scroll_top"] = True
        
        with st.spinner("1問目のニュース記事を準備しています..."):
            generate_next_news()
        st.rerun()

# 【画面2】質問画面
elif st.session_state["step"] == "question":
    current_q = st.session_state["q_num"]
    
    st.markdown(f"**第 {current_q} 問 / 全 {TOTAL_QUESTIONS} 問**")
    st.progress(current_q / TOTAL_QUESTIONS)
    
    st.markdown(f"""
    <div class="news-card">
        <div class="news-badge">提示記事 {current_q}</div>
        <div class="news-headline">{st.session_state["news_headline"]}</div>
        <div class="news-body">{st.session_state["news_body"]}</div>
    </div>
    """, unsafe_allow_html=True)
    
    with st.form(key=f"q_form_{current_q}"):
        trust_score = st.radio(
            "Q1.【必須】この記事の内容はどの程度信頼できると感じますか？",
            [
                "1: 非常に信頼できる",
                "2: やや信頼できる",
                "3: どちらとも言えない",
                "4: やや信頼できない",
                "5: 非常に信頼できない"
            ],
            index=None,
            key=f"score_{current_q}"
        )
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        reason = st.text_area(
            "Q2.【必須】そのように判断した理由や、気になった点をご記入ください",
            placeholder="例：具体的な数値があり信頼できる / 表現に違和感がある",
            height=130,
            key=f"reason_{current_q}"
        )
        
        submit_label = "次の問題へ進む ➔" if current_q < TOTAL_QUESTIONS else "回答を送信して完了する ➔"
        submitted = st.form_submit_button(submit_label)
        
        if submitted:
            if trust_score is None:
                st.error("⚠️ Q1の選択肢（1〜5）をいずれか1つ選択してください。")
            elif not reason or reason.strip() == "":
                st.error("⚠️ Q2の判断理由を入力してください。")
            else:
                response_time = round(time.time() - st.session_state["start_time"], 2)
                article_type = "フェイク(AI)" if st.session_state["is_fake"] else "本物(実在)"
                score_num = trust_score.split(":")[0].strip()
                score_label = trust_score.split(":")[1].strip()
                clean_headline = st.session_state["news_headline"].replace("\n", " ").replace("\r", "").strip()
                clean_body = st.session_state["news_body"].replace("\n", " ").replace("\r", "").strip()
                clean_reason = reason.replace("\n", " ").replace("\r", "").strip()

                if "answers" not in st.session_state:
                    st.session_state["answers"] = []

                st.session_state["answers"].append({
                    "participant_id": st.session_state["participant_id"],
                    "q_num": current_q,
                    "article_type": article_type,
                    "score_num": score_num,
                    "score_label": score_label,
                    "clean_reason": clean_reason,
                    "response_time": response_time,
                    "clean_headline": clean_headline,
                    "clean_body": clean_body
                })
                
                st.session_state["need_scroll_top"] = True
                
                if current_q < TOTAL_QUESTIONS:
                    st.session_state["q_num"] += 1
                    with st.spinner(f"{st.session_state['q_num']}問目のニュース記事を準備しています..."):
                        generate_next_news()
                    st.rerun()
                else:
                    save_all_results_to_csv(st.session_state["answers"])
                    st.session_state["answers"] = []
                    st.session_state["step"] = "result"
                    st.rerun()

# 【画面3】全10問完了画面
elif st.session_state["step"] == "result":
    st.balloons()
    st.markdown("""
    <div class="news-card" style="border-left-color: #16A34A !important; text-align: center; padding: 28px 16px;">
        <div class="news-headline" style="color: #15803D !important; font-size: 1.3rem;">回答が完了しました</div>
        <div class="news-body">
            全10問のアンケートへのご協力、誠にありがとうございました。<br>
            回答データは正常に記録されました。<br><br>
            このままブラウザを閉じて終了してください。
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("最初の画面に戻る（別の人が回答する場合）"):
        st.session_state["step"] = "start"
        st.session_state["need_scroll_top"] = True
        st.rerun()
