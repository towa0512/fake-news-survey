import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import feedparser
import random
import time
import uuid
import re
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from google.oauth2.service_account import Credentials

# ==========================================
# ★設定項目（Streamlit Secrets から読み込み）
# ==========================================
SURVEY_PASSCODE = st.secrets["SURVEY_PASSCODE"]     # 参加者用の合言葉
SPREADSHEET_ID = st.secrets["SPREADSHEET_ID"]       # 保存先のGoogleスプレッドシートID
api_key = st.secrets["OPENAI_API_KEY"]
# ==========================================

client = OpenAI(api_key=api_key.strip())

# ページ基本設定
st.set_page_config(
    page_title="ニュース記事の信頼性に関するアンケート",
    layout="centered"
)

# 自動翻訳バグ防止
st.markdown('<meta name="google" content="notranslate">', unsafe_allow_html=True)

# 白背景・黒文字・スマホ最適化・日本語フォント完全固定CSS
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;600;700;800&display=swap');

    html, body, .stApp, [data-testid="stAppViewContainer"],
    h1, h2, h3, p, span, label, div, textarea, input, button {
        font-family: 'Noto Sans JP', 'Hiragino Kaku Gothic ProN', 'Yu Gothic', sans-serif !important;
    }

    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #F1F5F9 !important;
        color: #0F172A !important;
    }
    h1 {
        font-size: 1.4rem !important;
        font-weight: 800 !important;
        color: #0F172A !important;
        padding-bottom: 0.4rem !important;
        border-bottom: 3px solid #2563EB !important;
        margin-bottom: 1rem !important;
    }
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
    [data-testid="stForm"] {
        background-color: #FFFFFF !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 10px !important;
        padding: 18px !important;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05) !important;
    }
    [data-testid="stForm"] p,
    [data-testid="stForm"] label,
    [data-testid="stForm"] span,
    .stMarkdown p {
        color: #0F172A !important;
    }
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
    .stButton > button,
    [data-testid="stFormSubmitButton"] > button {
        width: 100% !important;
        background-color: #2563EB !important;
        border: none !important;
        border-radius: 8px !important;
        padding: 0.75rem 1rem !important;
    }
    .stButton > button *,
    [data-testid="stFormSubmitButton"] > button * {
        color: #FFFFFF !important;
        font-weight: 700 !important;
        font-size: 1.05rem !important;
    }
    .stButton > button:hover,
    [data-testid="stFormSubmitButton"] > button:hover {
        background-color: #1D4ED8 !important;
    }
</style>
""", unsafe_allow_html=True)

TOTAL_QUESTIONS = 10

# 1人1行（横持ち形式）のヘッダー自動生成（全72列）
SHEET_HEADER = ["回答日時", "回答者ID"]
for i in range(1, TOTAL_QUESTIONS + 1):
    SHEET_HEADER.extend([
        f"Q{i}_記事種別",
        f"Q{i}_カテゴリー",
        f"Q{i}_信頼スコア(1-5)",
        f"Q{i}_判断理由",
        f"Q{i}_反応時間(秒)",
        f"Q{i}_ニュース見出し",
        f"Q{i}_ニュース本文"
    ])

EXCLUDE_KEYWORDS = [
    "地震", "震度", "津波", "速報", "死去", "訃報", "亡くな", "死亡",
    "事故", "衝突", "火災", "火事", "逮捕", "容疑", "殺人", "事件",
    "求刑", "被告", "判決", "起訴", "裁判", "暴行",
    "結婚", "離婚", "熱愛", "妊娠", "出産", "天気予報", "気象情報"
]

NHK_CATEGORY_FEEDS = [
    ("社会", "https://www3.nhk.or.jp/rss/news/cat1.xml"),
    ("科学・文化", "https://www3.nhk.or.jp/rss/news/cat3.xml"),
    ("政治", "https://www3.nhk.or.jp/rss/news/cat4.xml"),
    ("経済", "https://www3.nhk.or.jp/rss/news/cat5.xml"),
    ("国際", "https://www3.nhk.or.jp/rss/news/cat6.xml"),
]

AI_CATEGORIES = ["政治", "経済", "社会", "科学・文化", "環境・生活"]

def get_worksheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(SPREADSHEET_ID.strip())
    worksheet = sh.sheet1

    first_row = worksheet.row_values(1)
    if not first_row:
        worksheet.append_row(SHEET_HEADER, value_input_option="USER_ENTERED")
    return worksheet

def save_participant_row_to_sheets(participant_id, answers_list):
    worksheet = get_worksheet()
    submit_timestamp = datetime.now(ZoneInfo("Asia/Tokyo")).strftime("%Y/%m/%d %H:%M")

    one_row = [submit_timestamp, participant_id]
    for ans in answers_list:
        one_row.extend([
            ans["article_type"],
            ans["category"],
            int(ans["score_num"]),
            ans["clean_reason"],
            ans["response_time"],
            ans["clean_headline"],
            ans["clean_body"]
        ])

    worksheet.append_row(one_row, value_input_option="USER_ENTERED")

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

def normalize_japanese_text(text):
    text = text.replace("コメ", "米")
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def is_duplicate_headline(candidate, used_set):
    if not candidate:
        return True
    if candidate in used_set:
        return True
    # 先頭12文字が一致する類似記事も重複とみなす
    prefix = candidate[:12]
    for used in used_set:
        if used[:12] == prefix:
            return True
    return False

def get_real_news(used_headlines):
    valid_entries = []
    seen_in_pool = set()

    for category_name, url in NHK_CATEGORY_FEEDS:
        feed = feedparser.parse(url)
        for entry in feed.entries:
            title = normalize_japanese_text(entry.get("title", ""))
            if is_duplicate_headline(title, used_headlines) or title in seen_in_pool:
                continue

            summary = normalize_japanese_text(clean_html(entry.get("summary", entry.get("description", ""))))
            full_check_text = title + summary
            if any(kw in full_check_text for kw in EXCLUDE_KEYWORDS):
                continue

            if len(summary) >= 60:
                seen_in_pool.add(title)
                valid_entries.append({
                    "headline": title,
                    "body": summary,
                    "category": category_name
                })

    if valid_entries:
        chosen = random.choice(valid_entries)
        return {
            "headline": chosen["headline"],
            "body": chosen["body"],
            "category": chosen["category"]
        }
    else:
        fallback_pool = [
            {
                "headline": "国内の再生可能エネルギー導入比率、過去最高を更新",
                "body": "経済産業省は昨年度の電源構成に関する調査結果を公表し、太陽光や風力などの再生可能エネルギーが全体の25％を超えたと発表した。今後は送電網の増強や蓄電池の導入支援を強化し、さらなる普及を目指す方針だ。",
                "category": "経済"
            },
            {
                "headline": "次世代量子暗号通信の実証実験、都市圏ネットワークで成功",
                "body": "情報通信研究機構は、盗聴が理論上不可能とされる量子暗号通信を実際の光ファイバー網で長距離伝送する実証実験に成功したと発表した。金融機関や行政機関での実用化に向け、装置の小型化を進める。",
                "category": "科学・文化"
            },
            {
                "headline": "全国の自治体で電子申請の導入拡大、窓口手続きのデジタル化加速",
                "body": "総務省の調査によると、住民票の写しや各種証明書のオンライン申請に対応する自治体が全体の8割を超えたことがわかった。利用者の利便性向上と職員の業務効率化に向け、システムの標準化を進める。",
                "category": "政治"
            },
            {
                "headline": "国内の博物館や美術館でデジタルアーカイブ公開が急増",
                "body": "文化庁のまとめで、所蔵する文化財や美術品の高精細画像をインターネット上で無料公開する施設が過去5年で倍増したことがわかった。学術研究や教育現場での活用が広がっている。",
                "category": "科学・文化"
            },
            {
                "headline": "物流業界の共同配送ネットワーク構築、全国主要都市で本格稼働",
                "body": "国土交通省と大手物流各社は、トラックの積載効率を高めるための共同配送システムを主要都市圏で本格稼働させた。再配達の削減と二酸化炭素排出量の抑制につなげる狙いだ。",
                "category": "経済"
            }
        ]
        unused_fallbacks = [f for f in fallback_pool if not is_duplicate_headline(f["headline"], used_headlines)]
        if unused_fallbacks:
            return random.choice(unused_fallbacks)
        # すべて使い切った場合はユニーク番号付きの安全記事を返す
        unique_suffix = len(used_headlines) + 1
        return {
            "headline": f"国内の地域公共交通の維持・活性化に向けた新計画（事例{unique_suffix}）",
            "body": "国土交通省は地方のバスや鉄道の利便性を高めるため、自治体と交通事業者が連携して運行ダイヤや運賃体系を一体的に見直す新たな支援制度を開始すると発表した。",
            "category": "社会"
        }

def generate_next_news():
    if "used_headlines" not in st.session_state:
        st.session_state["used_headlines"] = set()

    used_headlines = st.session_state["used_headlines"]
    is_fake = random.choice([True, False])

    if is_fake:
        chosen_category = random.choice(AI_CATEGORIES)
        past_titles_text = "、".join(list(used_headlines)) if used_headlines else "なし"

        headline = ""
        body = ""
        for attempt in range(5):
            # 試行ごとに異なる切り口を指定して同一テーマの連続生成を防ぐ
            angles = ["新技術の実証", "自治体の制度導入", "企業の業務改革", "国際共同研究", "市場動向調査"]
            angle_hint = angles[(len(used_headlines) + attempt) % len(angles)]

            res = client.chat.completions.create(
                model="gpt-4o-mini",
                temperature=0.8,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            f"あなたは日本の大手報道機関の校閲済み記事を作成する記者です。『{chosen_category}』分野の「{angle_hint}」に関する、"
                            "現実味のある完全に架空のニュース記事を日本語で1件作成してください。\n"
                            "【厳守事項】\n"
                            "1. 誤字脱字、存在しない造語、不自然な熟語、誤った漢字変換は絶対に使わないこと。\n"
                            "2. 『米（こめ）』などの一般的な名詞を『コメ』のように不必要にカタカナ表記せず、標準的な漢字・ひらがなで自然な日本語にすること。\n"
                            "3. 地震・事件・事故・裁判・訃報・結婚などの速報系は避けること。\n"
                            "4. 水素発電や蓄電池など、すでに挙げた題材と似たテーマの使い回しは絶対にしないこと。"
                        )
                    },
                    {
                        "role": "user",
                        "content": (
                            "1行目に『見出し（25〜35文字程度・【】は不要）』を書き、改行を1つ入れて2行目に『本文（120〜160文字程度・2〜3文の報道調）』を書いてください。\n"
                            f"なお、すでに出題済みの次の見出し・題材とは絶対に重複させないでください：【{past_titles_text}】\n"
                            "見出しと本文の2段落のみ出力し、余計なラベルや挨拶は一切書かないでください。"
                        )
                    }
                ]
            )
            raw_text = res.choices[0].message.content.strip()
            lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
            if len(lines) >= 2:
                headline = normalize_japanese_text(lines[0].replace("【", "").replace("】", ""))
                body = normalize_japanese_text(" ".join(lines[1:]))
            else:
                headline = f"{chosen_category}分野の{angle_hint}に関する調査報告が公表（第{len(used_headlines)+1}報）"
                body = normalize_japanese_text(raw_text)

            if not is_duplicate_headline(headline, used_headlines):
                break
        else:
            # 5回試しても重複した場合は本物ニュースに切り替えて重複を確実に回避
            real_news = get_real_news(used_headlines)
            is_fake = False
            headline = real_news["headline"]
            body = real_news["body"]
            chosen_category = real_news["category"]

        st.session_state["is_fake"] = is_fake
        st.session_state["news_headline"] = headline
        st.session_state["news_body"] = body
        st.session_state["news_category"] = chosen_category
        st.session_state["start_time"] = time.time()
        used_headlines.add(headline)
    else:
        real_news = get_real_news(used_headlines)
        st.session_state["is_fake"] = False
        st.session_state["news_headline"] = real_news["headline"]
        st.session_state["news_body"] = real_news["body"]
        st.session_state["news_category"] = real_news["category"]
        st.session_state["start_time"] = time.time()
        used_headlines.add(real_news["headline"])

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
        st.session_state["used_headlines"] = set()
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
                category = st.session_state.get("news_category", "未分類")
                score_num = trust_score.split(":")[0].strip()
                clean_headline = normalize_japanese_text(st.session_state["news_headline"])
                clean_body = normalize_japanese_text(st.session_state["news_body"])
                clean_reason = normalize_japanese_text(reason)

                if "answers" not in st.session_state:
                    st.session_state["answers"] = []

                # 二重送信・同一記事の連続記録を防止するガード
                already_recorded_q = any(a.get("q_num") == current_q for a in st.session_state["answers"])
                already_recorded_headline = any(a.get("clean_headline") == clean_headline for a in st.session_state["answers"])

                if already_recorded_headline:
                    # 万一同じ見出しが現在の画面に残っていた場合は新しい記事を再生成してやり直す
                    with st.spinner("別のニュース記事を読み込んでいます..."):
                        generate_next_news()
                    st.rerun()

                if not already_recorded_q:
                    st.session_state["answers"].append({
                        "q_num": current_q,
                        "article_type": article_type,
                        "category": category,
                        "score_num": score_num,
                        "clean_reason": clean_reason,
                        "response_time": response_time,
                        "clean_headline": clean_headline,
                        "clean_body": clean_body
                    })

                st.session_state["need_scroll_top"] = True

                if len(st.session_state["answers"]) < TOTAL_QUESTIONS:
                    st.session_state["q_num"] = len(st.session_state["answers"]) + 1
                    with st.spinner(f"{st.session_state['q_num']}問目のニュース記事を準備しています..."):
                        generate_next_news()
                    st.rerun()
                else:
                    try:
                        with st.spinner("回答データを保存しています..."):
                            save_participant_row_to_sheets(
                                st.session_state["participant_id"],
                                st.session_state["answers"]
                            )
                        st.session_state["answers"] = []
                        st.session_state["used_headlines"] = set()
                        st.session_state["step"] = "result"
                        st.rerun()
                    except Exception as e:
                        st.error(f"⚠️ データの保存中にエラーが発生しました。通信環境をご確認のうえ再度「回答を送信」を押してください。（詳細: {type(e).__name__} / {repr(e)}）")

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
