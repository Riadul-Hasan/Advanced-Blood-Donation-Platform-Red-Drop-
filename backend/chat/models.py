from django.db import models
from django.contrib.auth.models import User
from donors.models import BloodRequest

class ChatRoom(models.Model):
    blood_request = models.ForeignKey(
        BloodRequest,
        on_delete=models.CASCADE,
        related_name="chat_rooms"
    )
    requester = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="requester_chats"
    )
    donor = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="donor_chats"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blood_request", "donor")

    def __str__(self):
        return f"{self.requester.username} ↔ {self.donor.username} - {self.id}"


class ChatMessage(models.Model):
    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name="messages"
    )
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender.username}: {self.message[:20]}"



class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('message', 'New Message'),
        ('help_offer', 'Help Offer'),
        ('donor_approved', 'Donor Approved'),
        ('donor_accepted', 'Donor Accepted Request'),
        ('request_created', 'New Blood Request Created'),
        ('system', 'System Notification'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=100)
    message = models.TextField()
    # CHANGE THIS LINE - Use 'donors.BloodRequest' instead of 'blood_request.BloodRequest'
    blood_request = models.ForeignKey('donors.BloodRequest', on_delete=models.SET_NULL, null=True, blank=True)
    sender = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='sent_notifications')
    chat_room = models.ForeignKey('ChatRoom', on_delete=models.SET_NULL, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.user.username} ({'read' if self.is_read else 'unread'})"