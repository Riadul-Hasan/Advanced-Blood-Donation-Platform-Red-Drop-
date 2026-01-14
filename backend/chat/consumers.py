import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import ChatRoom, ChatMessage


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        self.group_name = f"chat_{self.room_id}"
        self.user = self.scope["user"]

        if not self.user.is_authenticated:
            await self.close()
            return

        room = await self.get_room()

        # Permission check
        if self.user not in [room.requester, room.donor]:
            await self.close()
            return

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_text = data.get("message")

        if not message_text:
            return

        message = await self.save_message(message_text)

        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "chat_message",
                "sender": self.user.username,
                "message": message.message,
                "timestamp": str(message.timestamp),
            }
        )

    async def chat_message(self, event):
        await self.send(text_data=json.dumps(event))

    # =========================
    # DATABASE METHODS (SAFE)
    # =========================

    @database_sync_to_async
    def get_room(self):
        return ChatRoom.objects.select_related(
            "requester", "donor"
        ).get(id=self.room_id)

    @database_sync_to_async
    def save_message(self, message):
        return ChatMessage.objects.create(
            room_id=self.room_id,
            sender=self.user,
            message=message
        )
