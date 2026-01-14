# chat/views.py
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db.models import Q
from .models import ChatRoom, ChatMessage, Notification
import json
from django.shortcuts import get_object_or_404
from .utils import get_user_notifications, get_unread_notification_count

# ============ EXISTING VIEWS (DO NOT CHANGE) ============

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_chats(request):
    rooms = ChatRoom.objects.filter(
        Q(requester=request.user) | Q(donor=request.user)
    )

    return Response([
        {
            "room_id": r.id,
            "request_id": r.blood_request.id,
            "with": r.donor.username if r.requester == request.user else r.requester.username,
            "last_message_time": r.messages.last().timestamp if r.messages.exists() else r.created_at
        } for r in rooms
    ])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def chat_messages(request, room_id):
    room = ChatRoom.objects.get(id=room_id)

    if request.user not in [room.requester, room.donor]:
        return Response({"error": "Forbidden"}, status=403)

    messages = ChatMessage.objects.filter(room=room).order_by("timestamp")

    return Response([
        {
            "sender": m.sender.username,
            "message": m.message,
            "timestamp": m.timestamp
        } for m in messages
    ])

# @api_view(["POST"])
# @permission_classes([IsAuthenticated])
# def send_message(request):
#     try:
#         data = request.data
#         room_id = data.get('room_id')
#         message_text = data.get('message')
        
#         if not room_id or not message_text:
#             return Response({"error": "Room ID and message are required"}, status=400)
        
#         room = ChatRoom.objects.get(id=room_id)
        
#         # Check if user is part of this chat room
#         if request.user not in [room.requester, room.donor]:
#             return Response({"error": "Forbidden"}, status=403)
        
#         # Create message
#         message = ChatMessage.objects.create(
#             room=room,
#             sender=request.user,
#             message=message_text
#         )
        
#         return Response({
#             "id": message.id,
#             "sender": message.sender.username,
#             "message": message.message,
#             "timestamp": message.timestamp
#         })
        
#     except ChatRoom.DoesNotExist:
#         return Response({"error": "Chat room not found"}, status=404)
#     except Exception as e:
#         return Response({"error": str(e)}, status=500)

# get chatroom ID for a specific blood request and specific requester and donor..which will be used to directly open the chat room, when a donor click on chat button against a blood request he should chat also
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_chat_room_for_request(request, request_id, donor_id):
    room = get_object_or_404(
        ChatRoom,
        blood_request_id=request_id,
        donor_id=donor_id
    )

    # Allow access if user is either requester or donor
    if request.user not in (room.requester, room.donor):
        return Response(
            {"error": "You are not authorized to access this chat room"},
            status=403
        )

    return Response({
        "room_id": room.id
    })

# ============ NEW NOTIFICATION VIEWS ============

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_notifications(request):
    """
    Get all notifications for the current user
    """
    notifications = get_user_notifications(request.user)
    
    data = [{
        'id': n.id,
        'type': n.notification_type,
        'title': n.title,
        'message': n.message,
        'request_id': n.blood_request.id if n.blood_request else None,
        'sender_id': n.sender.id if n.sender else None,
        'sender_name': n.sender.username if n.sender else None,
        'room_id': n.chat_room.id if n.chat_room else None,
        'is_read': n.is_read,
        'created_at': n.created_at.isoformat() if n.created_at else None
    } for n in notifications]
    
    return Response(data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def mark_notification_read(request, notification_id):
    """
    Mark a specific notification as read
    """
    try:
        notification = Notification.objects.get(id=notification_id, user=request.user)
        notification.is_read = True
        notification.save()
        return Response({'status': 'success', 'message': 'Notification marked as read'})
    except Notification.DoesNotExist:
        return Response({'status': 'error', 'message': 'Notification not found'}, status=404)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def mark_all_notifications_read(request):
    """
    Mark all notifications as read for the current user
    """
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return Response({'status': 'success', 'message': 'All notifications marked as read'})

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def notification_count(request):
    """
    Get count of unread notifications
    """
    count = get_unread_notification_count(request.user)
    return Response({'count': count})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def send_message(request):
    try:
        data = request.data
        room_id = data.get('room_id')
        message_text = data.get('message')
        
        if not room_id or not message_text:
            return Response({"error": "Room ID and message are required"}, status=400)
        
        room = ChatRoom.objects.get(id=room_id)
        
        # Check if user is part of this chat room
        if request.user not in [room.requester, room.donor]:
            return Response({"error": "Forbidden"}, status=403)
        
        # Determine who is the receiver
        receiver = room.donor if request.user == room.requester else room.requester
        
        # Create message
        message = ChatMessage.objects.create(
            room=room,
            sender=request.user,
            message=message_text
        )
        
        # Create notification for the receiver
        from .utils import create_message_notification
        create_message_notification(
            sender=request.user,
            receiver=receiver,
            chat_room=room,
            message_content=message_text
        )
        
        return Response({
            "id": message.id,
            "sender": message.sender.username,
            "message": message.message,
            "timestamp": message.timestamp
        })
        
    except ChatRoom.DoesNotExist:
        return Response({"error": "Chat room not found"}, status=404)
    except Exception as e:
        return Response({"error": str(e)}, status=500)

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_notification(request, notification_id):
    """
    Delete a specific notification
    """
    try:
        notification = Notification.objects.get(id=notification_id, user=request.user)
        notification.delete()
        return Response({'status': 'success', 'message': 'Notification deleted'})
    except Notification.DoesNotExist:
        return Response({'status': 'error', 'message': 'Notification not found'}, status=404)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_all_notifications(request):
    """
    Delete all notifications for the current user
    """
    try:
        count = Notification.objects.filter(user=request.user).delete()[0]
        return Response({
            'status': 'success', 
            'message': f'{count} notification(s) deleted'
        })
    except Exception as e:
        return Response({'status': 'error', 'message': str(e)}, status=500)