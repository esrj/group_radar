import os
import json
from django.http import HttpResponse, JsonResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from django.shortcuts import render
from django.conf import settings
from django.urls import reverse
from .models import LineUser, LineGroup ,WatchService ,GroupMember
from linebot.exceptions import LineBotApiError
from django.views.decorators.http import require_GET,require_POST
import urllib.parse
from django.http import JsonResponse
import json
from .models import LineUser, LineGroup, WatchService, Message
from linebot.models import (
    MessageEvent, TextMessage, TextSendMessage,JoinEvent,LeaveEvent,FollowEvent,    TemplateSendMessage,ButtonsTemplate, PostbackAction,PostbackEvent,FlexSendMessage,
)


# 從環境變數讀取 LINE 設定
CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
CHANNEL_SECRET = os.environ.get("LINE_CHANNEL_SECRET")

if CHANNEL_ACCESS_TOKEN is None or CHANNEL_SECRET is None:
    raise ValueError("請在 .env 設定 LINE_CHANNEL_ACCESS_TOKEN / LINE_CHANNEL_SECRET")

line_bot_api = LineBotApi(CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)

# 指定要監控的人（之後填）
TARGET_USER_ID = os.environ.get("LINE_TARGET_USER_ID")   # 被盯的人
ADMIN_USER_ID = os.environ.get("LINE_ADMIN_USER_ID")     # 收通知的人

@csrf_exempt
def callback(request):
    if request.method != 'POST':
        return HttpResponseBadRequest("Invalid method")

    # 1. 取得簽章
    signature = request.META.get('HTTP_X_LINE_SIGNATURE', '')

    # 2. 取得 request body (JSON)
    body = request.body.decode('utf-8')

    # 3. 驗證與處理事件
    try:
        handler.handle(body, signature)

    except InvalidSignatureError:
        return HttpResponseForbidden("Invalid signature")

    return HttpResponse("OK")

def liff_page(request):
    liff_id = getattr(settings, "LINE_LIFF_ID", "")
    user_id = request.GET.get("user_id")

    group_members = []
    if user_id:
        group_members = GroupMember.objects.filter(user__line_user_id=user_id)
    print(user_id)
    print(group_members)

    api_my_groups_url = request.build_absolute_uri(
        reverse("api_my_groups")
    )

    return render(request, "page.html", {
        "LIFF_ID": liff_id,
        "GROUP_MEMBERS": group_members,
        "API_MY_GROUPS_URL": api_my_groups_url,
    })

@csrf_exempt
def save(request):
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "invalid method"}, status=405)

    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "invalid json"}, status=400)

    group_id = data.get("group_id")
    if "---" not in group_id:
        return JsonResponse({"ok": False, "error": "invalid group_id"}, status=400)
    type = group_id.split('---')[0]
    group_id = group_id.split('---')[1]
    name = (data.get("name") or "").strip()
    user_id = data.get("user_id")

    if not group_id or not name or not user_id:
        return JsonResponse(
            {"ok": False, "error": "missing group_id / name / user_id"},
            status=400,
        )

    follower, _ = LineUser.objects.get_or_create(line_user_id=user_id)
    group = None
    try:
        group = LineGroup.objects.get(line_group_id=group_id)
    except LineGroup.DoesNotExist:
        try:
            group = LineGroup.objects.get(pk=group_id)
        except LineGroup.DoesNotExist:
            return JsonResponse(
                {"ok": False, "error": f"LineGroup not found: {group_id}"},
                status=400,
            )

    target_type = "person" if type == "person" else "keyword"

    ws, created = WatchService.objects.get_or_create(
        follower=follower,
        group=group,
        target_text=name,
        target_type=target_type,
    )

    return JsonResponse(
        {
            "ok": True,
            "created": created,
            "id": ws.id,
        }
    )

# @csrf_exempt
# def api_my_groups(request):
#     user_id = None
#     if request.method == "POST":
#         try:
#             data = json.loads(request.body.decode("utf-8") or "{}")
#         except json.JSONDecodeError:
#             data = {}
#         user_id = data.get("user_id") or request.POST.get("user_id")
#     else:
#         user_id = request.GET.get("user_id")

#     if not user_id:
#         return JsonResponse(
#             {"ok": False, "error": "missing user_id"},
#             status=400,
#         )

#     members = (
#         GroupMember.objects
#         .select_related("group")
#         .filter(user__line_user_id=user_id)
#     )

#     groups = []
#     for member in members:
#         group = member.group
#         label = group.name or group.line_group_id

#         watches = []
#         messages = []
#         for w in group.watch_services.all(): # 以 group 往下找
#             watches.append({
#                 "id": w.id,
#                 "target_text": w.target_text,
#                 "target_type": w.target_type,
#                 "follower": w.follower.line_user_id,
#             })
        
#         messages = []
#         for m in group.messages.order_by("-time")[:10]:   # 例如只抓最新 20 筆
#             messages.append({
#                 "id": m.id,
#                 "msg": m.msg,
#                 "name": m.name,
#                 "picture_url": m.picture_url,
#                 "time": m.time.isoformat(),
#             })
            

#         groups.append({
#             "id": group.id,
#             "line_group_id": group.line_group_id,
#             "name": group.name,
#             "picture_url": getattr(group, "picture_url", ""),
#             "label": label,
#             "watches": watches,  
#             "messages":messages
#         })

#     return JsonResponse({
#         "ok": True,
#         "groups": groups,
#     })

from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from .models import LineUser, GroupMember, LineGroup, WatchService, Message
import json


@csrf_exempt
def api_my_groups(request):
    """
    回傳：指定 LINE user 加入的群組列表
    ＋ 該 user 在各群組底下「自己」建立的 watch 規則
    ＋ 群組最近幾筆訊息（僅顯示內容、不含敏感資訊）
    """
    # 1) 取 user_id（跟你原本邏輯相同）
    if request.method == "POST":
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            data = {}
        user_id = data.get("user_id") or request.POST.get("user_id")
    else:
        user_id = request.GET.get("user_id")

    if not user_id:
        return JsonResponse(
            {"ok": False, "error": "missing user_id"},
            status=400,
        )

    # 2) 確認這個 user 確實存在於資料庫
    try:
        follower = LineUser.objects.get(line_user_id=user_id)
    except LineUser.DoesNotExist:
        # 可以視情況回 403 or 404
        return JsonResponse(
            {"ok": False, "error": "unknown user"},
            status=403,
        )

    # 3) 找出「這個 user 在哪些群組裡」
    members = (
        GroupMember.objects
        .select_related("group")
        .filter(user=follower)
        .order_by("group_id")
    )

    groups = []

    for member in members:
        group = member.group
        label = group.name or group.line_group_id

        # 4) 只抓「這個 follower 在這個 group 之下」的 watch 規則
        watches_qs = (
            group.watch_services
            .filter(follower=follower)
            .select_related("follower")   # 小優化，雖然你現在只用到 id
        )

        watches = []
        for w in watches_qs:
            watches.append({
                "id": w.id,
                "target_text": w.target_text,
                "target_type": w.target_type,
                # 如果前端根本不需要 follower，可以直接不回傳，避免多餘資訊
                # "follower": w.follower.line_user_id,
            })

        # 5) 最近訊息（最多 10 筆）
        messages = []
        for m in group.messages.order_by("-time")[:10]:
            messages.append({
                "id": m.id,
                "msg": m.msg,
                "name": m.name,
                "picture_url": m.picture_url,
                "time": m.time.isoformat(),   # 前端再轉成「幾分鐘前」等相對時間
            })

        groups.append({
            "id": group.id,
            "line_group_id": group.line_group_id,
            "name": group.name,
            "picture_url": getattr(group, "picture_url", ""),
            "label": label,
            "watches": watches,
            "messages": messages,
        })

    return JsonResponse({
        "ok": True,
        "groups": groups,
    })

@csrf_exempt
def delete(request):
    if request.method != "DELETE":
        return JsonResponse({"ok": False, "error": "invalid method"}, status=405)

    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "invalid json"}, status=400)

    watch_id = data.get("watch_id")
    if not watch_id:
        return JsonResponse({"ok": False, "error": "missing watch_id"}, status=400)

    qs = WatchService.objects.filter(id=watch_id)

    if not qs.exists():
        return JsonResponse({"ok": False, "error": "watch_service not found"}, status=404)

    qs.delete()
    return JsonResponse({"ok": True})
# ======================== event listen ======================== #

@handler.add(MessageEvent, message=TextMessage)
def handle_message(event: MessageEvent):
    # print(event)
    text = event.message.text
    user_id = event.source.user_id

    # 處理私訊
    if event.source.type == "user":
        return

    elif event.source.type == "group":
        if text == '/setadmin':
            user, _ = LineUser.objects.get_or_create(
                line_user_id=user_id
            )
            group_id = event.source.group_id
            print("[群組訊息]", group_id, user_id, text)

            group, _ = LineGroup.objects.get_or_create(
                line_group_id=group_id
            )

            GroupMember.objects.get_or_create(
                group=group,
                user=user
            )
        else:
            user_id  = event.source.user_id
            group_id = event.source.group_id
            text     = event.message.text          # 群組發話內容

            try:
                profile = line_bot_api.get_group_member_profile(group_id, user_id)
                display_name = profile.display_name
                picture_url = profile.picture_url
            except:
                display_name = "(無法取得)"
                picture_url = ""

            service = WatchService.objects.filter(
                group__line_group_id = group_id,
                target_text = display_name,
                target_type = "person"
            ).first()

            if service:
                try:
                    group_summary = line_bot_api.get_group_summary(group_id)
                    group_name = group_summary.group_name
                except:
                    group_name = "群組"

                follower_user = service.follower   

                msg = f"{display_name} 在{group_name}發言：\n{text}"

                line_bot_api.push_message(
                    follower_user.line_user_id,
                    TextSendMessage(text=msg)
                )

                group, _ = LineGroup.objects.get_or_create(
                    line_group_id=group_id
                )
                # 儲存資料
                Message.objects.create(
                    msg=text,                     # 群組發言內容
                    name=display_name,            # 發話者
                    picture_url=picture_url,      # 你若後面要加可再填
                    group = group
                )
            else:
                keyword_services = WatchService.objects.filter(
                    group__line_group_id=group_id,
                    target_type="keyword"
                ).exclude(target_text__isnull=True).exclude(target_text="")

                matched_service = None
                for ws in keyword_services:
                    kw = ws.target_text.strip()
                    if not kw:
                        continue
                    if kw.lower() in text.lower():
                        matched_service = ws
                        break

                if matched_service:
                    print("找到 keyword 觸發：", matched_service.target_text)
                    follower_user = matched_service.follower
                    line_bot_api.push_message(
                        follower_user.line_user_id,
                        TextSendMessage(text=f"關鍵字「{matched_service.target_text}」出現在訊息：\n{text}")
                    )
                    group, _ = LineGroup.objects.get_or_create(
                        line_group_id=group_id
                    )
                    # 儲存資料
                    Message.objects.create(
                        msg=text,                     # 群組發言內容
                        name=display_name,            # 發話者
                        picture_url=picture_url,      # 你若後面要加可再填
                        group = group
                    )

        return
    else:
        print("[Room 訊息]", event)

@handler.add(LeaveEvent)
def handle_leave(event: LeaveEvent):
    source_type = event.source.type  # 'group' 或 'room'

    if source_type == "group":
        group_id = event.source.group_id
        print("Bot 被移出群組 =", group_id)

        # 根據 line_group_id 找到對應的 LineGroup 並刪除
        deleted_count, _ = LineGroup.objects.filter(
            line_group_id=group_id
        ).delete()

        print(f"已刪除 LineGroup（以及其相關資料）筆數: {deleted_count}")

    elif source_type == "room":
        room_id = event.source.room_id
        print("Bot 被移出多人聊天室 =", room_id)
        # 如果你未來有為 room 做模型，也可以在這裡做相同的清理

@handler.add(FollowEvent)
def handle_follow(event: FollowEvent):
    user_id = event.source.user_id

    display_name = ""
    picture_url = ""

    try:
        profile = line_bot_api.get_profile(user_id)
        display_name = profile.display_name
        picture_url = profile.picture_url or ""
        print(profile.status_message)
    except LineBotApiError:
        pass

    LineUser.objects.update_or_create(
        line_user_id=user_id,
        defaults={
            "display_name": display_name,
            "picture_url": picture_url,
        }
    )

@handler.add(JoinEvent)
def handle_join(event: JoinEvent):
    source_type = event.source.type   # 'group' 或 'room'
    print(f"[JoinEvent] type={source_type}")

    if source_type == "group":
        group_id = event.source.group_id

        # 1) 建立 / 取得 LineGroup
        group, created = LineGroup.objects.get_or_create(
            line_group_id=group_id
        )

        # 2) 嘗試抓群組名稱 / 圖片
        try:
            summary = line_bot_api.get_group_summary(group_id)
            group_name = summary.group_name or ""
            picture_url = getattr(summary, "picture_url", "") or ""

            updates = []
            if group_name and group.name != group_name:
                group.name = group_name
                updates.append("name")
            if picture_url and getattr(group, "picture_url", "") != picture_url:
                group.picture_url = picture_url
                updates.append("picture_url")

            if updates:
                group.save(update_fields=updates)

            print(f"[JoinEvent] group_name={group_name!r}, picture_url={picture_url!r}")
        except LineBotApiError as e:
            print(f"[JoinEvent] get_group_summary 失敗: {e}")
            group_name = group.name or "群組"
            picture_url = ""

        # ============== Flex 綁定卡片 ==============
        data = urllib.parse.urlencode({
            "action": "bind_member",
            "gid": str(group.id),
        })

        # Flex 內容（用 dict 寫）
        bubble = {
            "type": "bubble",
            "hero": {
                "type": "image",
                "url": picture_url or "https://via.placeholder.com/1024x512.png?text=Group",
                "size": "full",
                "aspectRatio": "20:9",
                "aspectMode": "cover"
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {
                        "type": "text",
                        "text": "綁定群組通知",
                        "weight": "bold",
                        "size": "lg"
                    },
                    {
                        "type": "text",
                        "text": group_name or group.line_group_id,
                        "size": "sm",
                        "color": "#888888",
                        "wrap": True
                    },
                    {
                        "type": "text",
                        "text": "按下方按鈕即可成為這個群組的通知對象。",
                        "size": "sm",
                        "wrap": True,
                        "margin": "md"
                    },
                ]
            },
            "footer": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {
                        "type": "button",
                        "style": "primary",          # ✅ 實心按鈕
                        "color": "#1DB446",          # LINE 綠
                        "height": "sm",
                        "action": {
                            "type": "postback",
                            "label": "綁定我",
                            "data": data
                        }
                    }
                ],
                "flex": 0
            }
        }

        try:
            line_bot_api.reply_message(
                event.reply_token,
                FlexSendMessage(
                    alt_text="綁定群組通知",
                    contents=bubble
                )
            )
        except Exception as e:
            print("[JoinEvent] reply flex error:", e)

    elif source_type == "room":
        print(f"[JoinEvent] 目前未處理 room，source={event.source}")

@handler.add(PostbackEvent)
def handle_postback(event: PostbackEvent):

    params = dict(urllib.parse.parse_qsl(event.postback.data))
    action = params.get("action")

    # 只處理我們在 JoinEvent 裡送出的那顆按鈕
    if action == "bind_member":
        gid = params.get("gid")
        if not gid:
            return
        if event.source.type != "group":
            return
        group = LineGroup.objects.filter(id=gid).first()
        if not group:
            return
        user_id = event.source.user_id
        if not user_id:
            return

        user, _ = LineUser.objects.get_or_create(line_user_id=user_id)
        member, created = GroupMember.objects.get_or_create(
            group=group,
            user=user
        )

        try:
            line_bot_api.push_message(
                user_id,
                TextSendMessage(
                    text=f"你已在群組「{group.name}」完成綁定 "
                )
            )
        except LineBotApiError as e:
            print("push_message 發送失敗：", e)
