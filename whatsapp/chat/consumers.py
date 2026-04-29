import json
from .models import Message
from asgiref.sync import sync_to_async
from django.contrib.auth.models import User
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        print("WebSocket Trying To Connect")
        try:
            # require authenticated user for notifications and to identify sender
            user = self.scope.get('user')
            if not user or not user.is_authenticated:
                # reject anonymous websocket connections
                await self.close()
                return

            # room subscription
            self.room_name = self.scope['url_route']['kwargs']['room_name']
            self.room_group_name = f'chat_{self.room_name}'

            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )

            # per-user subscription for notifications
            self.user_group_name = f'user_{user.username}'
            await self.channel_layer.group_add(
                self.user_group_name,
                self.channel_name
            )

            await self.accept()
            print(f"WebSocket accepted for room: {self.room_name} (user={user.username})")

            # Mark unread private messages in this room as read for this user
            if self.room_name != 'general':
                try:
                    # get ids first, then update so we can notify senders
                    ids = await sync_to_async(list)(Message.objects.filter(room=self.room_name, recipient=user, read=False).values_list('id', flat=True))
                    if ids:
                        await sync_to_async(Message.objects.filter(id__in=ids).update)(read=True)
                        # notify clients in the room about these reads
                        await self.channel_layer.group_send(
                            self.room_group_name,
                            {
                                'type': 'read_update',
                                'message_ids': ids,
                            }
                        )
                        # notify all devices for this user to clear unread badge for the room
                        try:
                            await self.channel_layer.group_send(
                                f'user_{user.username}',
                                {
                                    'type': 'clear_notification',
                                    'room': self.room_name,
                                }
                            )
                        except Exception:
                            pass
                    # notify the connecting client to clear badge locally
                    await self.send(text_data=json.dumps({'marked_read': True, 'room': self.room_name}))
                except Exception as e:
                    print('Error marking messages read on connect:', repr(e))

        except Exception as e:
            print('WebSocket connect error:', repr(e))
            await self.close()

    async def disconnect(self, close_code):
        # Leave groups on disconnect
        try:
            await self.channel_layer.group_discard(
                f'chat_{self.room_name}',
                self.channel_name
            )
        except Exception:
            pass
        try:
            if hasattr(self, 'user_group_name') and self.user_group_name:
                await self.channel_layer.group_discard(self.user_group_name, self.channel_name)
        except Exception:
            pass

    async def receive(self, text_data):
        data = json.loads(text_data)
        action = data.get('action', 'send')

        # Use authenticated sender from scope
        sender = self.scope.get('user')
        if not sender or not sender.is_authenticated:
            return

        # Explicit mark-read request from client (used when switching rooms without a full reload)
        if action == 'mark_read':
            room_to_mark = data.get('room')
            if room_to_mark:
                try:
                    ids = await sync_to_async(list)(Message.objects.filter(room=room_to_mark, recipient=sender, read=False).values_list('id', flat=True))
                    if ids:
                        await sync_to_async(Message.objects.filter(id__in=ids).update)(read=True)
                        await self.channel_layer.group_send(
                            f'chat_{room_to_mark}',
                            {
                                'type': 'read_update',
                                'message_ids': ids,
                            }
                        )
                        # also clear notifications for this user's devices
                        try:
                            await self.channel_layer.group_send(
                                f'user_{sender.username}',
                                {
                                    'type': 'clear_notification',
                                    'room': room_to_mark,
                                }
                            )
                        except Exception:
                            pass
                    # confirm to the requester that marking succeeded
                    await self.send(text_data=json.dumps({'marked_read': True, 'room': room_to_mark}))
                except Exception as e:
                    print('Error handling mark_read:', repr(e))
            return

        # Send new message
        if action == 'send':
            message = data.get('message')
            if not message:
                return

            temp_id = data.get('temp_id')

            # Determine recipient for private one-to-one rooms
            recipient_user = None
            if '_' in self.room_name and self.room_name != 'general':
                # be robust: split only once to preserve potential underscores in usernames
                parts = self.room_name.split('_', 1)
                if len(parts) == 2:
                    a, b = parts[0], parts[1]
                    # check which part is the sender (case-insensitive), pick the other
                    if a.lower() == sender.username.lower():
                        candidate = b
                    elif b.lower() == sender.username.lower():
                        candidate = a
                    else:
                        # fallback: try to match either part to an existing user
                        candidate = None
                        try:
                            u = await sync_to_async(User.objects.get)(username__iexact=a)
                            if u.username.lower() != sender.username.lower():
                                candidate = a
                        except Exception:
                            pass
                        if candidate is None:
                            try:
                                u = await sync_to_async(User.objects.get)(username__iexact=b)
                                if u.username.lower() != sender.username.lower():
                                    candidate = b
                            except Exception:
                                pass
                    if candidate:
                        try:
                            recipient_user = await sync_to_async(User.objects.get)(username__iexact=candidate)
                        except Exception:
                            recipient_user = None

            msg = await sync_to_async(Message.objects.create)(
                user=sender,
                room=self.room_name,
                content=message,
                recipient=recipient_user,
                read=(recipient_user is None),
            )

            # Broadcast to room (includes id so clients can track)
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'id': msg.id,
                    'temp_id': temp_id,
                    'message': message,
                    'username': sender.username,
                    'room': self.room_name,
                    'timestamp': msg.timestamp.isoformat(),
                    'edited': msg.edited,
                    'deleted': msg.deleted,
                    'delivered': msg.delivered,
                    'read': msg.read,
                }
            )

            # Also send a user-level notification for private messages so recipient sees badge update in real-time
            if recipient_user:
                try:
                    await self.channel_layer.group_send(
                        f'user_{recipient_user.username}',
                        {
                            'type': 'notify',
                            'from_username': sender.username,
                            'room': self.room_name,
                            'message': message,
                            'id': msg.id,
                        }
                    )
                except Exception:
                    pass

        # Delivery acknowledgement from recipient
        elif action == 'delivered':
            msg_id = data.get('message_id')
            if not msg_id:
                return
            try:
                updated = await sync_to_async(Message.objects.filter(id=msg_id, delivered=False).update)(delivered=True, delivered_at=timezone.now())
                if updated:
                    await self.channel_layer.group_send(
                        self.room_group_name,
                        {
                            'type': 'delivery_update',
                            'message_id': msg_id,
                            'delivered': True,
                        }
                    )
            except Exception:
                pass

        # Edit message
        elif action == 'edit':
            msg_id = data.get('message_id')
            new_text = data.get('content')
            if not msg_id or new_text is None:
                return
            try:
                # only allow the owner to edit
                msg_obj = await sync_to_async(Message.objects.get)(id=msg_id)
                if msg_obj.user_id != sender.id:
                    return
                await sync_to_async(Message.objects.filter(id=msg_id).update)(content=new_text, edited=True, edited_at=timezone.now())
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'edit_message',
                        'message_id': msg_id,
                        'content': new_text,
                        'edited_at': timezone.now().isoformat(),
                    }
                )
            except Message.DoesNotExist:
                return

        # Delete message
        elif action == 'delete':
            msg_id = data.get('message_id')
            if not msg_id:
                return
            try:
                msg_obj = await sync_to_async(Message.objects.get)(id=msg_id)
                if msg_obj.user_id != sender.id:
                    return
                await sync_to_async(Message.objects.filter(id=msg_id).update)(deleted=True, deleted_at=timezone.now(), content='')
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'delete_message',
                        'message_id': msg_id,
                    }
                )
            except Message.DoesNotExist:
                return

    # Handlers for group_send types
    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'chat_message',
            'id': event.get('id'),
            'temp_id': event.get('temp_id'),
            'message': event.get('message'),
            'username': event.get('username'),
            'room': event.get('room'),
            'timestamp': event.get('timestamp'),
            'edited': event.get('edited'),
            'deleted': event.get('deleted'),
            'delivered': event.get('delivered'),
            'read': event.get('read'),
        }))

    async def delivery_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'delivery_update',
            'message_id': event.get('message_id'),
            'delivered': event.get('delivered'),
        }))

    async def edit_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'edit_message',
            'message_id': event.get('message_id'),
            'content': event.get('content'),
            'edited_at': event.get('edited_at'),
        }))

    async def delete_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'delete_message',
            'message_id': event.get('message_id'),
        }))

    async def read_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'read_update',
            'message_ids': event.get('message_ids', []),
        }))

    async def notify(self, event):
        # For backward-compatible notifications
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'from': event.get('from_username'),
            'room': event.get('room'),
            'message': event.get('message'),
        }))
