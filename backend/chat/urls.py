from django.urls import path
from .views import my_chats, chat_messages, send_message, get_chat_room_for_request, get_notifications, mark_notification_read, mark_all_notifications_read, notification_count, delete_notification, delete_all_notifications

urlpatterns = [
    path("my-chats/", my_chats),
    path("chat-messages/<int:room_id>/", chat_messages),
    path("send-message/", send_message),  # Add this line
    path("chat-room/<int:request_id>/<int:donor_id>/",get_chat_room_for_request,name="get-chat-room-for-request"),
    
    # ============ NEW NOTIFICATION URLS ============
    path('notifications/', get_notifications, name='get_notifications'),
    path('notifications/<int:notification_id>/mark-read/', mark_notification_read, name='mark_notification_read'),
    path('notifications/mark-all-read/', mark_all_notifications_read, name='mark_all_notifications_read'),
    path('notifications/count/', notification_count, name='notification_count'),
    path('notifications/<int:notification_id>/delete/', delete_notification, name='delete_notification'), 
    path('notifications/delete-all/', delete_all_notifications, name='delete_all_notifications'),
    
]