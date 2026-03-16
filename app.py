import streamlit as st
import gspread
import pandas as pd
from datetime import datetime, timedelta, timezone
from oauth2client.service_account import ServiceAccountCredentials
import uuid

# ==========================================
# 💡 設定
# ==========================================
# 先ほどGASで設定したスプレッドシートのID
SPREADSHEET_ID = "1Vo-PNNLa1hU1SMWO6H1Uw6ZMS41kyuQ92xqixeibtJ0"

# ページの設定
st.set_page_config(page_title="子ども食堂 リマインド管理", page_icon="🍛", layout="centered")

# カスタムHTML/CSS（温かみのあるデザインにするための装飾）
st.markdown("""
    <style>
    .main-title {
        color: #E67E22;
        text-align: center;
        font-family: 'Helvetica Neue', Arial, sans-serif;
    }
    .stButton>button {
        background-color: #E67E22;
        color: white;
        border-radius: 8px;
        width: 100%;
        font-weight: bold;
    }
    .stButton>button:hover {
        background-color: #D35400;
        color: white;
    }
    </style>
    <h1 class="main-title">🍛 子ども食堂 リマインド管理</h1>
    <p style="text-align: center; color: #666;">LINEグループへの自動送信を予約する画面です</p>
    <hr>
""", unsafe_allow_html=True)

# ==========================================
# 💡 スプレッドシートへの接続関数
# ==========================================
@st.cache_resource
def get_gspread_client():
    # 認証用のスコープ設定
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    # ※後述する credentials.json を同じフォルダに配置してください
    creds = ServiceAccountCredentials.from_json_keyfile_name('credentials.json', scope)
    client = gspread.authorize(creds)
    return client

# 日本時間の取得用
JST = timezone(timedelta(hours=+9), 'JST')

# ==========================================
# 💡 メイン処理
# ==========================================
try:
    # 接続
    client = get_gspread_client()
    sheet = client.open_by_key(SPREADSHEET_ID)
    
    # シートの取得
    groups_sheet = sheet.worksheet("Groups")
    reminders_sheet = sheet.worksheet("Reminders")

    # Groupsシートからデータを取得し、プルダウン用の辞書を作成 { "グループ名": "グループID" }
    groups_data = groups_sheet.get_all_records()
    # 「Group_Name」が空、または「未設定」のものはそのまま表示して注意喚起
    group_dict = {f"{row['Group_Name']} ({row['Group_ID'][:5]}...)": row['Group_ID'] for row in groups_data}

    if not group_dict:
        st.warning("⚠️ ボットがまだどのLINEグループにも招待されていないか、Groupsシートが空です。")
    
    else:
        # -----------------------------------
        # リマインド登録フォーム
        # -----------------------------------
        st.subheader("📅 新しいリマインドを予約")
        
        with st.form("reminder_form", clear_on_submit=True):
            # 1. 送信先の選択
            selected_group_label = st.selectbox("送信先LINEグループ", options=list(group_dict.keys()))
            
            # 2. 日時の選択（デフォルトは明日の17時）
            col1, col2 = st.columns(2)
            with col1:
                send_date = st.date_input("送信日", value=datetime.now(JST) + timedelta(days=1))
            with col2:
                send_time = st.time_input("送信時間", value=datetime.strptime("17:00", "%H:%M").time())
            
            # 3. メッセージ内容
            message_text = st.text_area("メッセージ内容", height=150, 
                                        placeholder="明日は子ども食堂の日です！\nメニューはカレーライス🍛です。\nみんな遊びに来てね！")
            
            # 送信ボタン
            submitted = st.form_submit_button("予約する")
            
            if submitted:
                if not message_text.strip():
                    st.error("メッセージ内容を入力してください。")
                else:
                    # スプレッドシートに書き込むデータの作成
                    target_group_id = group_dict[selected_group_label]
                    # 日時を文字列に結合 (例: 2026/03/20 17:00:00)
                    dt_str = f"{send_date.strftime('%Y/%m/%d')} {send_time.strftime('%H:%M:00')}"
                    unique_id = "RM-" + str(uuid.uuid4())[:8] # 短いランダムID
                    
                    # Remindersシートの末尾に追加
                    # 列: [ID, Send_Time, Message, Target_Group_ID, Status, Sent_At]
                    new_row = [unique_id, dt_str, message_text, target_group_id, "", ""]
                    reminders_sheet.append_row(new_row)
                    
                    st.success(f"✅ {dt_str} のリマインドを予約しました！")
                    st.balloons() # 予約成功時の演出🎉

        # -----------------------------------
        # 予約一覧の表示
        # -----------------------------------
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.subheader("📋 予約済みのリマインド一覧")
        
        # Remindersシートのデータを取得してデータフレーム化
        reminders_data = reminders_sheet.get_all_records()
        if reminders_data:
            df = pd.DataFrame(reminders_data)
            
            # 画面表示用にデータを少し見やすく整形
            display_df = df[['Send_Time', 'Message', 'Status']].copy()
            display_df.rename(columns={'Send_Time': '送信予定日時', 'Message': 'メッセージ', 'Status': '状態'}, inplace=True)
            
            # 状態（Status）を分かりやすく日本語変換
            display_df['状態'] = display_df['状態'].replace({'': '⏳ 送信待ち', 'DONE': '✅ 送信済', 'ERROR': '❌ エラー'})
            
            # 最新の予約が上に来るように並び替え
            display_df = display_df.sort_values(by='送信予定日時', ascending=False).reset_index(drop=True)
            
            # 表を表示
            st.dataframe(display_df, use_container_width=True)
        else:
            st.info("現在予約されているリマインドはありません。")

except Exception as e:
    st.error(f"エラーが発生しました: {e}")
    st.write("Google Sheetsの認証設定やシート名（Groups, Reminders）が正しいか確認してください。")
