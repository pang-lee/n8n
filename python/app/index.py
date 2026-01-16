import os
import sys
from datetime import datetime
from dotenv import load_dotenv # type:ignore
from flask import Flask, request, abort # type:ignore
from linebot.v3 import (
    WebhookHandler
)# type:ignore
from linebot.v3.exceptions import (
    InvalidSignatureError
)# type:ignore
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    MessagingApiBlob,
    ReplyMessageRequest,
    TextMessage
)# type:ignore
from linebot.v3.webhooks import (
    MessageEvent,
    TextMessageContent,
    FileMessageContent,
    ImageMessageContent
)# type:ignore

# 載入 .env
load_dotenv()

# --- 設定區 ---
CHANNEL_ACCESS_TOKEN = os.getenv('LINE_CHANNEL_ACCESS_TOKEN')
CHANNEL_SECRET = os.getenv('LINE_CHANNEL_SECRET')
DOWNLOAD_DIR = '/downloads'
app = Flask(__name__)

# 初始化檢查
if not CHANNEL_ACCESS_TOKEN or not CHANNEL_SECRET:
    print("錯誤: 請設定 LINE_CHANNEL_ACCESS_TOKEN 與 LINE_CHANNEL_SECRET 環境變數")
    sys.exit(1)

# --- v3 初始化流程 ---
configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)

api_client = ApiClient(configuration)
messaging_api = MessagingApi(api_client)
messaging_api_blob = MessagingApiBlob(api_client)

# 確保基礎下載目錄存在
if not os.path.exists(DOWNLOAD_DIR):
    os.makedirs(DOWNLOAD_DIR)

# --- 輔助函式：取得今天的資料夾 ---
def get_today_dir():
    today_str = datetime.now().strftime('%Y-%m-%d')
    today_path = os.path.join(DOWNLOAD_DIR, today_str)
    if not os.path.exists(today_path):
        os.makedirs(today_path)
    return today_path

# --- Webhook 入口 ---
@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)
    app.logger.info("Request body: " + body)

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return 'OK'

# --- 測試頁面 ---
@app.route("/")
def home():
    return "LINE Bot File Saver (v3) is Running!"

# --- 處理文字訊息 (包含特殊指令解析) ---
@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    raw_text = event.message.text
    
    # 1. 統一將全形冒號 (：) 轉為半形冒號 (:) 方便處理
    # 這樣使用者輸入 md：檔名：內容 也可以通
    normalized_text = raw_text.replace('：', ':')
    
    # 2. 判斷是否為 md: 或 txt: 開頭
    if normalized_text.lower().startswith("md:") or normalized_text.lower().startswith("txt:"):
        
        # 使用 split 切割字串，參數 2 代表只切前兩個冒號，保留內容中的冒號
        # 預期結果 parts = ['md', '檔名', '內容...']
        parts = normalized_text.split(':', 2)
        
        # 檢查格式是否正確 (必須要有 3 個部分)
        if len(parts) < 3:
            messaging_api.reply_message(
                ReplyMessageRequest(
                    reply_token=event.reply_token,
                    messages=[TextMessage(text="⚠️ 格式錯誤。\n請使用：md:檔名:內容")]
                )
            )
            return

        # 取出資料
        # parts[0] 是指令 (md/txt)
        filename_part = parts[1].strip() # 去除檔名頭尾空白
        content_to_save = parts[2]       # 內容 (不做 strip，保留排版)

        # 簡單驗證檔名
        if not filename_part:
            filename_part = "未命名"

        # 自動補上 .txt 副檔名 (如果使用者沒打)
        if not filename_part.endswith('.txt') and not filename_part.endswith('.md'):
            filename_part += ".txt"

        # 儲存邏輯
        target_dir = get_today_dir()
        save_path = os.path.join(target_dir, filename_part)

        # 寫入檔案
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(content_to_save)
        
        print(f"文字已存檔: {save_path}")

        # 回覆成功訊息
        messaging_api.reply_message(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=f"✅ 文字筆記已儲存！\n📄 檔名：{filename_part}")]
            )
        )
        return

    # 3. 如果不是指令，處理 Ping 測試
    if raw_text.lower() == "ping":
        messaging_api.reply_message(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text="Pong! 請試試看輸入：\nmd:測試筆記:這是內容")]
            )
        )

# --- 處理檔案訊息 (已新增回覆訊息) ---
@handler.add(MessageEvent, message=FileMessageContent)
def handle_file_message(event):
    message_id = event.message.id
    file_name = event.message.file_name
    
    target_dir = get_today_dir()
    save_path = os.path.join(target_dir, file_name)
    
    # 防止檔名重複
    if os.path.exists(save_path):
        save_path = os.path.join(target_dir, f"{message_id}_{file_name}")

    # 下載檔案
    file_content = messaging_api_blob.get_message_content(message_id)

    with open(save_path, 'wb') as fd:
        fd.write(file_content)
            
    print(f"檔案已下載至: {save_path}")

    # [新增] 回覆上傳成功
    messaging_api.reply_message(
        ReplyMessageRequest(
            reply_token=event.reply_token,
            messages=[TextMessage(text=f"✅ 檔案上傳成功！\n📂 {file_name}")]
        )
    )

# --- 處理圖片訊息 (已新增回覆訊息) ---
@handler.add(MessageEvent, message=ImageMessageContent)
def handle_image_message(event):
    message_id = event.message.id
    file_name = f"{message_id}.jpg"
    
    target_dir = get_today_dir()
    save_path = os.path.join(target_dir, file_name)

    # 下載圖片
    file_content = messaging_api_blob.get_message_content(message_id)

    with open(save_path, 'wb') as fd:
        fd.write(file_content)
            
    print(f"圖片已下載至: {save_path}")

    # [新增] 回覆上傳成功
    messaging_api.reply_message(
        ReplyMessageRequest(
            reply_token=event.reply_token,
            messages=[TextMessage(text=f"✅ 圖片已備份！\n🖼️ {file_name}")]
        )
    )

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)