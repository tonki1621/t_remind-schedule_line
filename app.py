import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta, timezone
import uuid

# ==========================================
# 💡 設定
# ==========================================
# ここにGASで発行した「ウェブアプリのURL」を貼り付けてください
GAS_URL = "https://script.google.com/macros/s/AKfycbyra0X5G1BD1he79OaqBXRkK4Uf3DeTULP7CpSlvAxcYzkjcf_o4LfSm04Ml4gdwmEdoQ/exec"

# ページの設定
st.set_page_config(page_title="子ども食堂 リマインド管理", page_icon="🍛", layout="centered")

# カスタムHTML/CSS（デザイン装飾）
st.markdown("""
    <style>
    .main-title { color: #E67E22; text-align: center; font-family: 'Helvetica Neue', Arial, sans-serif; }
    .stButton>button { background-color: #E67E22; color: white; border-radius: 8px; width: 100%; font-weight: bold; }
    .stButton>button:hover { background-color: #D35400; color: white; }
    </style>
    <h1 class="main-title">🍛 子ども食堂 リマインド管理</h1>
    <p style="text-align: center; color: #666;">LINEグループへの自動送信を予約する画面です</p>
    <hr>
""", unsafe_allow_html=True)

# ==========================================
# 💡 GASとの通信用関数
# ==========================================
def fetch_from_gas(action, payload=None):
    """GASのdoPostに向けてJSONデータを送信する関数"""
    data = {"action": action}
    if payload:
        data["payload"] = payload
    try:
        response = requests.post(GAS_URL, json=data)
        result = response.json()
        if result.get("status") == "success":
            return result.get("data")
        else:
            st.error(f"GASエラー: {result.get('message')}")
            return None
    except Exception as e:
        st.error(f"通信エラー: {e}")
        return None

# 日本時間の取得用
JST = timezone(timedelta(hours=+9), 'JST')

# ==========================================
# 💡 メイン処理
# ==========================================
# 1. グループ一覧の取得
groups_data = fetch_from_gas("get_groups")

if groups_data is None:
    st.warning("GASとの通信に失敗しました。URLが正しいか確認してください。")
elif len(groups_data) == 0:
    st.warning("⚠️ ボットがまだどのLINEグループにも招待されていないか、Groupsシートが空です。")
else:
    # プルダウン用の辞書を作成 { "グループ名 (IDの先頭)": "グループID" }
    group_dict = {f"{g['group_name']} ({g['group_id'][:5]}...)": g['group_id'] for g in groups_data}

    # -----------------------------------
    # リマインド登録フォーム
    # -----------------------------------
    st.subheader("📅 新しいリマインドを予約")
    
    with st.form("reminder_form", clear_on_submit=True):
        selected_group_label = st.selectbox("送信先LINEグループ", options=list(group_dict.keys()))
        
        col1, col2 = st.columns(2)
        with col1:
            send_date = st.date_input("送信日", value=datetime.now(JST) + timedelta(days=1))
        with col2:
            send_time = st.time_input("送信時間", value=datetime.strptime("17:00", "%H:%M").time())
        
        message_text = st.text_area("メッセージ内容", height=150, 
                                    placeholder="明日は子ども食堂の日です！\nメニューはカレーライス🍛です。\nみんな遊びに来てね！")
        
        submitted = st.form_submit_button("予約する")
        
        if submitted:
            if not message_text.strip():
                st.error("メッセージ内容を入力してください。")
            else:
                # 送信用のデータを作成
                dt_str = f"{send_date.strftime('%Y/%m/%d')} {send_time.strftime('%H:%M:00')}"
                unique_id = "RM-" + str(uuid.uuid4())[:8]
                
                payload = {
                    "id": unique_id,
                    "send_time": dt_str,
                    "message": message_text,
                    "target_group_id": group_dict[selected_group_label]
                }
                
                # GASに送信してスプレッドシートに書き込んでもらう
                res = fetch_from_gas("add_reminder", payload)
                if res == "success":
                    st.success(f"✅ {dt_str} のリマインドを予約しました！")
                    st.balloons()

    # -----------------------------------
    # 予約一覧の表示
    # -----------------------------------
    st.markdown("<br><br>", unsafe_allow_html=True)
    st.subheader("📋 予約済みのリマインド一覧")
    
    # GASからリマインド一覧を取得
    reminders_data = fetch_from_gas("get_reminders")
    if reminders_data:
        df = pd.DataFrame(reminders_data)
        
        # 表示用に整理
        display_df = df[['send_time', 'message', 'status']].copy()
        display_df.rename(columns={'send_time': '送信予定日時', 'message': 'メッセージ', 'status': '状態'}, inplace=True)
        
        # ステータスを日本語化
        display_df['状態'] = display_df['状態'].replace({'': '⏳ 送信待ち', 'DONE': '✅ 送信済', 'ERROR': '❌ エラー'})
        
        # 日時順に並び替え
        display_df = display_df.sort_values(by='送信予定日時', ascending=False).reset_index(drop=True)
        
        st.dataframe(display_df, use_container_width=True)
    else:
        st.info("現在予約されているリマインドはありません。")
