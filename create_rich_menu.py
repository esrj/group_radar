import os
from linebot import LineBotApi
from linebot.models import (
    RichMenu, RichMenuArea, RichMenuBounds,
    PostbackAction, MessageAction, URIAction
)

# 建議從 .env 讀，但這裡先簡化寫死或用 os.environ
CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
if not CHANNEL_ACCESS_TOKEN:
    raise RuntimeError("請先在環境變數設定 LINE_CHANNEL_ACCESS_TOKEN")

line_bot_api = LineBotApi(CHANNEL_ACCESS_TOKEN)

def main():
    # 1. 建立 RichMenu 結構（還沒有圖片）
    rich_menu_to_create = RichMenu(
        size={"width": 2500, "height": 843},
        selected=True,  # 是否預設顯示（先設 True，也可以之後用 API 切換）
        name="sample-richmenu",
        chat_bar_text="開啟選單",  # 使用者在聊天室下方看到的文字
        areas=[
            RichMenuArea(
                bounds=RichMenuBounds(x=0, y=0, width=1250, height=843),
                action=MessageAction(label="功能 A", text="我要功能 A")
            ),

            RichMenuArea(
                bounds=RichMenuBounds(x=1250, y=0, width=1250, height=843),
                action=URIAction(
                    label="開啟網站",
                    uri="https://liff.line.me/2008542061-yo4rppGZ"
                )
            )
        ]
    )

    # 2. 呼叫 API 建立 RichMenu（會回傳 rich_menu_id）
    rich_menu_id = line_bot_api.create_rich_menu(rich_menu=rich_menu_to_create)
    print("建立完成，rich_menu_id =", rich_menu_id)

    # 3. 上傳圖片（richmenu.png 要放在同一個資料夾）
    with open("richmenu.png", "rb") as f:
        line_bot_api.set_rich_menu_image(
            rich_menu_id,
            "image/png",
            f
        )
    print("圖片上傳完成")

    # 4. 設定為預設 Rich Menu（所有加好友的人都會看到）
    line_bot_api.set_default_rich_menu(rich_menu_id)
    print("已設為預設 Rich Menu")

if __name__ == "__main__":
    main()