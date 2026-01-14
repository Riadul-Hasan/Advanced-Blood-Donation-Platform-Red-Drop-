# chat/utils.py
from django.contrib.auth import get_user_model
from .models import Notification, ChatRoom

User = get_user_model()

def create_message_notification(sender, receiver, chat_room, message_content):
    """
    Create a notification when a new message is sent
    """
    notification = Notification.objects.create(
        user=receiver,
        notification_type='message',
        title=f"New message from {sender.username}",
        message=message_content[:100] + ("..." if len(message_content) > 100 else ""),
        sender=sender,
        chat_room=chat_room,
        blood_request=chat_room.blood_request if chat_room.blood_request else None,
        is_read=False
    )
    return notification

def create_help_offer_notification(requester, helper, blood_request, message):
    """
    Create a notification when someone offers help
    """
    notification = Notification.objects.create(
        user=requester,
        notification_type='help_offer',
        title=f"New help offer for Request #{blood_request.id}",
        message=f"{helper.username} offered to help: {message[:100]}{'...' if len(message) > 100 else ''}",
        sender=helper,
        blood_request=blood_request,
        is_read=False
    )
    return notification

def create_donor_approved_notification(donor, requester, blood_request):
    """
    Create a notification when a donor is approved
    """
    notification = Notification.objects.create(
        user=donor,
        notification_type='donor_approved',
        title=f"You've been approved for Request #{blood_request.id}",
        message=f"{requester.username} has approved you as a donor. You can now chat with them.",
        sender=requester,
        blood_request=blood_request,
        is_read=False
    )
    return notification

def create_donor_accepted_notification(requester, donor, blood_request):
    """
    Create a notification when a donor accepts a request
    """
    notification = Notification.objects.create(
        user=requester,
        notification_type='donor_accepted',
        title=f"New donor accepted Request #{blood_request.id}",
        message=f"{donor.username} has accepted your blood request and is waiting for your approval.",
        sender=donor,
        blood_request=blood_request,
        is_read=False
    )
    return notification

def create_new_request_notification(users, blood_request):
    """
    Create notifications for users when a new blood request is created
    (for users with matching blood type)
    """
    notifications = []
    for user in users:
        notification = Notification.objects.create(
            user=user,
            notification_type='request_created',
            title=f"New blood request #{blood_request.id} needs your blood type",
            message=f"Emergency: {blood_request.blood_group} blood needed at {blood_request.detail_address[:50]}...",
            blood_request=blood_request,
            is_read=False
        )
        notifications.append(notification)
    return notifications

def get_unread_notification_count(user):
    """Get count of unread notifications for a user"""
    return Notification.objects.filter(user=user, is_read=False).count()

def get_user_notifications(user, limit=50):
    """Get notifications for a user"""
    return Notification.objects.filter(user=user).order_by('-created_at')[:limit]