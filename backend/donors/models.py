from django.db import models
from django.contrib.auth.models import User
from .constants import BLOOD_GROUPS
from django.utils import timezone
from datetime import timedelta


class DonorProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS)
    phone = models.CharField(max_length=15)
    detailed_address = models.TextField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.blood_group} -UserID:{self.user.id}"

def format_12h(dt):
    if not dt:
        return None

    # Convert UTC → local timezone (Asia/Dhaka)
    dt = timezone.localtime(dt)

    return dt.strftime("%b %d, %Y %I:%M %p")

class BloodRequest(models.Model):
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS, blank=True, null=True)
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name="requests_sent", null=True, blank=True)
    donors = models.ManyToManyField(User, related_name="requests_received") 
    accepted_donors = models.ManyToManyField(User, related_name="accepted_requests", blank=True)
    accepted_count = models.IntegerField(default=0)  # Track accepted donors
    request_ignored_by_donors = models.ManyToManyField(User, related_name="ignored_donors", blank=True)
    rejected_donors_by_requester = models.ManyToManyField(User, related_name="rejected_donor_request", blank=True)
    final_donors = models.ManyToManyField(User, related_name="final_donors", blank=True)
    status = models.CharField(max_length=10, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    total_accepted = models.IntegerField(null=True, blank=True, default=0)
    detail_address = models.CharField(max_length=100, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    
    #Appointment features
    urgency = models.CharField(max_length=10, null=True, blank=True)
    full_name = models.CharField(max_length=100, null=True, blank=True)
    donation_date = models.DateField( null=True, blank=True)
    donation_time = models.TimeField( null=True, blank=True)
    contact_number = models.IntegerField(null=True, blank=True)
    note = models.TextField(null=True, blank=True)
    
    @property
    def created_at_12h(self):
        if not self.created_at:
            return None
        local_dt = timezone.localtime(self.created_at)
        return local_dt.strftime("%b %d, %Y %I:%M %p")
    

    def __str__(self):
        return f"{self.requester.username} requested for {self.blood_group} Blood --- {self.id}"

class DonationHistory(models.Model):
    donor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="donations", null=True, blank=True)
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_donations", null=True, blank=True)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.donor.username} donated to {self.receiver.username}"
    
class HelpRequester(models.Model):
    blood_request_id = models.IntegerField(10, blank=True, null=True)
    helper = models.ForeignKey(DonorProfile,on_delete=models.SET_NULL,null=True,blank=True,related_name="helper")
    requester = models.ForeignKey(DonorProfile,on_delete=models.SET_NULL,null=True,blank=True,
    related_name="requester")
    
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS)
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=15)
    message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    
    def __str__(self):
        requester_name = self.requester.user.username if self.requester and self.requester.user else "Unknown"
        helper_name = self.helper.user.username if self.helper and self.helper.user else "Unknown"

        return f"{requester_name} - {self.blood_group} Blood | Helper: {helper_name}"
    
    
    
class CustomBloodRequest(models.Model):
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS, blank=True, null=True)
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name="custom_requests_sent", null=True, blank=True)
    donors = models.ManyToManyField(User, related_name="custom_requests_received")
    accepted_donors = models.ManyToManyField(User, related_name="accepted_custom_requests", blank=True)
    accepted_count = models.IntegerField(default=0)
    request_ignored_by_donors = models.ManyToManyField(User, related_name="ignored_custom_donors", blank=True)
    rejected_donors_by_requester = models.ManyToManyField(User, related_name="rejected_custom_donor_request", blank=True)
    final_donors = models.ManyToManyField(User, related_name="custom_final_donors", blank=True)
    status = models.CharField(max_length=10, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    total_accepted = models.IntegerField(null=True, blank=True, default=0)
    detail_address = models.CharField(max_length=100, null=True, blank=True)
    
    contact_number = models.IntegerField()
    note = models.TextField(null=True, blank=True)
    donation_date = models.DateField(null=True, blank=True)
    donation_time = models.TimeField(null=True, blank=True)
    receiver_latitude = models.FloatField(null=True, blank=True)
    receiver_longitude = models.FloatField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.requester.username} requested for {self.blood_group} Blood"




class EmailOTP(models.Model):
    email = models.EmailField(unique=True, default="old@example.com")
    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now=True)
    is_verified = models.BooleanField(default=False)

    def is_expired(self):
        return timezone.now() > self.created_at + timedelta(minutes=3)

    def __str__(self):
        return f"{self.email} - {self.otp}"
    
    
class PasswordResetOTP(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.otp}"
    
    
class UserHistory(models.Model):
    blood_request_id = models.IntegerField(10, blank=True, null=True)
    
    # Requester Data
    blood_requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name="history_requester", null=True, blank=True)
    requester_username = models.CharField(max_length=150, null=True, blank=True)
    requester_email = models.EmailField(null=True, blank=True)
    
    # Donor Data
    blood_donor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="history_donor", null=True, blank=True)
    blood_donor_username = models.CharField(max_length=150, null=True, blank=True)
    blood_donor_email = models.EmailField(null=True, blank=True)
    
    blood_request_type = models.CharField(max_length=50, null=True, blank=True)
    
    request_created_at_timestamp = models.DateTimeField(null=True, blank=True)
    last_updated_at_timestamp = models.DateTimeField(null=True, blank=True)
    request_status = models.CharField(max_length=50, null=True, blank=True)
    
    traking_helpers = models.BooleanField(default=False, null=True, blank=True)
     # ✅ Multiple helpers
    helpers = models.ManyToManyField(
        User,
        related_name="helped_requests", null=True,
        blank=True
    )
    
    request_deleted = models.BooleanField(default=False, null=True, blank=True)
    

    def __str__(self):
        return f"Blood ReqID: {self.blood_request_id} - Requester: {self.requester_username} - {self.request_status} - Donor: {self.blood_donor_username} - at {self.request_created_at_timestamp} - {self.request_deleted}"