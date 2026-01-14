# donors/views.py
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from math import radians, cos, sin, sqrt, atan2, asin
from django.views.decorators.csrf import csrf_exempt
from rest_framework.permissions import AllowAny
import random
from datetime import datetime
from django.db.models import Count
from django.db.models import Q
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from .models import (
    DonorProfile, BloodRequest,
    DonationHistory, HelpRequester, CustomBloodRequest, UserHistory
)
from .serializers import (
    DonorProfileSerializer, BloodRequestSerializer,
    DonationHistorySerializer, HelpRequesterSerializer,
    CustomBloodRequestSerializer
)
from django.db import IntegrityError
from .models import EmailOTP
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from .models import PasswordResetOTP
from chat.models import ChatRoom, Notification  # ADD THIS IMPORT
from django.utils import timezone

# ===============================
# AUTH
# ===============================
@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def signup(request):
    data = request.data

    if User.objects.filter(username=data["username"]).exists():
        return Response({"error": "Username already exists"}, status=400)

    if User.objects.filter(email=data["email"]).exists():
        return Response({"error": "Email already exists"}, status=400)

    user = User.objects.create_user(
        username=data["username"],
        email=data["email"],
        password=data["password"],
        is_active=False
    )

    DonorProfile.objects.create(
        user=user,
        blood_group=data["blood_group"],
        phone=data["phone"],
        detailed_address=data["detailed_address"],
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
    )

    # 🔹 FIXED: Use email instead of user
    otp = str(random.randint(100000, 999999))
    EmailOTP.objects.update_or_create(
        email=user.email,
        defaults={"otp": otp, "is_verified": False}
    )

    send_mail(
        "Email Verification OTP",
        f"Your OTP is {otp}. It will expire in 3 minutes.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )

    return Response(
        {"message": "Registration successful. OTP sent to email."},
        status=201
    )

@csrf_protect
@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    identifier = request.data.get("identifier")  # username OR email
    password = request.data.get("password")

    if not identifier or not password:
        return Response({"error": "Username/email and password are required"}, status=400)

    # Find user by email or username
    user = User.objects.filter(email__iexact=identifier).first() if "@" in identifier else User.objects.filter(username__iexact=identifier).first()

    if not user:
        return Response({"error": "Invalid credentials"}, status=401)

    # Check if user is active
    if not user.is_active:
        return Response({"error": "Account not active. Please verify your email first."}, status=403)

    auth_user = authenticate(request, username=user.username, password=password)
    if not auth_user:
        return Response({"error": "Invalid credentials"}, status=401)

    # ✅ Create session
    login(request, auth_user)

    return Response({
        "message": "Login successful",
        "username": auth_user.username,
        "email": auth_user.email
    })


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])   # 🔑 REQUIRED
def logout_view(request):
    logout(request)
    return Response({"message": "Logged out"})


@csrf_protect
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password_view(request):
    user = request.user

    old_password = request.data.get("old_password")
    new_password = request.data.get("new_password")
    confirm_password = request.data.get("confirm_password")

    if not old_password or not new_password or not confirm_password:
        return Response(
            {"error": "Old password, new password, and confirm password are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Check old password
    if not user.check_password(old_password):
        return Response(
            {"error": "Old password is incorrect"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Check new password match
    if new_password != confirm_password:
        return Response(
            {"error": "New passwords do not match"},
            status=status.HTTP_400_BAD_REQUEST
        )


    # Set new password
    user.set_password(new_password)
    user.save()

    # Keep user logged in after password change
    update_session_auth_hash(request, user)

    return Response(
        {"message": "Password changed successfully"},
        status=status.HTTP_200_OK
    )
# ===============================
# LOCATION UPDATE
# ===============================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def update_location(request):
    profile = request.user.donorprofile
    profile.latitude = request.data.get("latitude")
    profile.longitude = request.data.get("longitude")
    profile.save()
    return Response({"status": "success"})


# ===============================
# 🔥 HAVERSINE — NOT MISSED
# ===============================
def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
    c = 2 * asin(sqrt(a))
    r = 6371
    return c * r


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def search_blood(request):
    try:
        print(f"🔍 Search blood request from: {request.user.username}")
        print(f"📦 Request data: {request.data}")
        
        user_profile = request.user.donorprofile
        
        # Validate required fields
        blood_group = request.data.get("blood_group")
        if not blood_group:
            return Response({"error": "Blood group is required"}, status=400)
        
        radius = float(request.data.get("radius", 5))
        urgency = request.data.get("urgency", "normal")
        
        if urgency not in ['normal', 'emergency']:
            urgency = 'normal'
        
        if not user_profile.latitude or not user_profile.longitude:
            return Response({
                "success": False,
                "error": "Location not set",
                "message": "Please update your location in your profile"
            }, status=400)
        
        print(f"📍 User location: {user_profile.latitude}, {user_profile.longitude}")
        print(f"⚠️ Urgency level: {urgency}")
        
        donors = DonorProfile.objects.filter(
            blood_group=blood_group,
            latitude__isnull=False,
            longitude__isnull=False
        ).exclude(user=request.user)
        
        print(f"🩸 Total donors with blood group {blood_group}: {donors.count()}")
        
        nearby = []
        for donor in donors:
            try:
                distance = haversine(
                    user_profile.latitude, user_profile.longitude,
                    donor.latitude, donor.longitude
                )
                if distance <= radius:
                    nearby.append({
                        "id": donor.id,
                        "user": {
                            "id": donor.user.id,
                            "username": donor.user.username,
                            "email": donor.user.email
                        },
                        "blood_group": donor.blood_group,
                        "latitude": float(donor.latitude),
                        "longitude": float(donor.longitude),
                        "distance": round(distance, 2),
                        "phone": donor.phone if donor.phone else None,
                    })
            except Exception as e:
                print(f"⚠️ Error processing donor {donor.id}: {e}")
                continue
        
        print(f"✅ Found {len(nearby)} nearby donors")
        
        request_id = None
        blood_request = None
        
        if nearby:
            try:
                existing_request = False
                
                if existing_request:
                    blood_request = existing_request
                    request_id = blood_request.id
                else:
                    request_data = {
                        "blood_group": blood_group,
                        "requester": request.user,
                        "status": "Pending",
                        "urgency": urgency,
                        "total_accepted": 0
                    }
                    
                    if urgency == 'normal':
                        request_data.update({
                            "detail_address": request.data.get("detail_address", ""),
                            "description": request.data.get("description", ""),
                            "full_name": request.data.get("full_name", ""),
                            "donation_date": request.data.get("donation_date"),
                            "donation_time": request.data.get("donation_time"),
                            "contact_number": request.data.get("contact_number"),
                            "note": request.data.get("note", "")
                        })
                    else:
                        request_data.update({
                            "detail_address": request.data.get("detail_address", ""),
                            "description": request.data.get("description", "")
                        })
                    
                    blood_request = BloodRequest.objects.create(**request_data)
                    request_id = blood_request.id
                    print(f"✅ Blood request created: {request_id}")
                
                donor_users = User.objects.filter(id__in=[d["user"]["id"] for d in nearby])
                blood_request.donors.add(*donor_users)
                blood_request.save()
                
                print(f"👥 Added {donor_users.count()} donors to request {request_id}")
                
                # ---------- USER HISTORY (UPDATED MODEL) ----------
                now = timezone.now()
                history_objects = []

                for donor_user in donor_users:
                    history_objects.append(
                        UserHistory(
                            blood_request_id =blood_request.id,
                            blood_requester=request.user,
                            requester_username=request.user.username,
                            requester_email=request.user.email,
                            blood_donor=donor_user,
                            blood_donor_username=donor_user.username,
                            blood_donor_email=donor_user.email,
                            blood_request_type=urgency,
                            request_created_at_timestamp=now,
                            last_updated_at_timestamp=now,
                            request_status="Blood request created"
                        )
                    )
                
                UserHistory.objects.bulk_create(history_objects)
                
            except Exception as e:
                print(f"❌ Error creating blood request: {str(e)}")
                import traceback
                traceback.print_exc()
        
        return Response({
            "success": True,
            "count": len(nearby),
            "request_id": request_id,
            "user_location": {
                "lat": user_profile.latitude,
                "lng": user_profile.longitude
            },
            "search_radius": radius,
            "blood_group": blood_group,
            "urgency": urgency,
            "donors": nearby,
            "message": (
                f"{'Emergency' if urgency == 'emergency' else 'Normal'} request created "
                f"and {len(nearby)} donors notified"
                if nearby else "No donors found in the area"
            )
        })
        
    except Exception as e:
        print(f"❌ ERROR in search_blood: {str(e)}")
        import traceback
        traceback.print_exc()
        return Response({
            "success": False,
            "error": str(e)
        }, status=500)

# ===============================
# DASHBOARD VIEW
# ===============================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard(request):
    user = request.user
    user_profile = DonorProfile.objects.get(user=user)
    
    # Get user's blood group
    user_blood_group = user_profile.blood_group
    
    # My requests - requests created by me
    my_requests = BloodRequest.objects.filter(requester=user)
    
    # Active requests matching my blood group (excluding my own requests and ignored ones)
    active_my_group = BloodRequest.objects.filter(
        blood_group=user_blood_group
    ).exclude(
        Q(requester=user) |
        Q(request_ignored_by_donors=user)|
        Q(rejected_donors_by_requester=user)| 
        # if total_accepted >=2 but user not in final_donors, then also exclude
        Q(total_accepted__gte=2) & ~Q(final_donors=user)
    )
    
    # Active requests for other blood types (excluding my blood group and ignored ones)
    active_other = BloodRequest.objects.filter(
        status="Pending"
    ).exclude(
        Q(requester=user) |
        Q(blood_group=user_blood_group) |
        Q(request_ignored_by_donors=user)
    )
    
    # Help posts where I offered help
    help_posts = HelpRequester.objects.filter(
        requester=user_profile
    )
    print(help_posts)
    
    
    return Response({
        "my_requests": BloodRequestSerializer(my_requests, many=True).data,
        "active_my_group": BloodRequestSerializer(active_my_group, many=True).data,
        "active_other": BloodRequestSerializer(active_other, many=True).data,
        "help_posts": HelpRequesterSerializer(help_posts, many=True).data
    })

# ===============================
# ACCEPT BLOOD REQUEST (WITH NOTIFICATION)
# ===============================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def accept_blood_request(request, request_id):
    try:
        br = get_object_or_404(BloodRequest, id=request_id)
        
        # Check if user has already accepted or is the requester
        if request.user == br.requester:
            return Response({"error": "You cannot accept your own request"}, status=400)
        
        if br.accepted_donors.filter(id=request.user.id).exists():
            return Response({"error": "You have already accepted this request"}, status=400)
        
        # Add user to accepted donors
        br.accepted_donors.add(request.user)
        br.accepted_count = br.accepted_donors.count()
        
        # Update status if enough donors
        if br.accepted_count >= 2:
            br.status="Ongoing"
        
        br.save()
        
        # ---------- UPDATE USER HISTORY ----------
        now = timezone.now()

        history = UserHistory.objects.filter(
            blood_request_id=br.id,
            blood_donor=request.user
        ).first()

        if history:
            history.last_updated_at_timestamp = now
            history.request_status = "Accepted By Donor, Waiting for requester approval"
            history.save()
        
        # CREATE NOTIFICATION FOR REQUESTER
        Notification.objects.create(
            user=br.requester,  # The requester gets notified
            notification_type='donor_accepted',
            title=f"New donor accepted Request #{br.id}",
            message=f"{request.user.username} has accepted your blood request and is waiting for your approval.",
            sender=request.user,  # The donor who accepted
            blood_request=br,
            is_read=False
        )
        
        # Return updated request data
        return Response({
            "status": "accepted",
            "request": BloodRequestSerializer(br).data
        })
        
    except Exception as e:
        return Response({"error": str(e)}, status=500)

# ===============================
# APPROVE DONOR (WITH NOTIFICATION)
# ===============================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def approve_blood_request(request, request_id, donor_id):
    try:
        br = get_object_or_404(BloodRequest, id=request_id)
        donor = get_object_or_404(User, id=donor_id)
        
        # Check if requester is approving
        if request.user != br.requester:
            return Response({"error": "Only the requester can approve donors"}, status=403)
        
        # Check if donor has accepted the request
        if not br.accepted_donors.filter(id=donor_id).exists():
            return Response({"error": "Donor has not accepted this request"}, status=400)
        
        # Add to final donors and remove from accepted if needed
        br.final_donors.add(donor)
        br.total_accepted = br.final_donors.count()
        
        if br.total_accepted >= 2:
            br.status="Fulfilled"
        
        # Create donation history
        DonationHistory.objects.create(
            donor=donor,
            receiver=request.user,
            date=timezone.now()
        )
        br.save()
        
        # ---------- UPDATE USER HISTORY ----------
        now = timezone.now()

        history = UserHistory.objects.filter(
            blood_request_id=br.id,
            blood_requester=request.user
        ).first()

        if history:
            history.last_updated_at_timestamp = now
            history.request_status = "Approved by Requester"
            history.save()
        
        ChatRoom.objects.get_or_create(
            blood_request=br,
            requester=request.user,
            donor=donor
        )

        DonationHistory.objects.create(donor=donor, receiver=request.user)
        
        # CREATE NOTIFICATION FOR DONOR
        Notification.objects.create(
            user=donor,  # The donor gets notified
            notification_type='donor_approved',
            title=f"You've been approved for Request #{br.id}",
            message=f"{request.user.username} has approved you as a donor. You can now chat with them.",
            sender=request.user,  # The requester who approved
            blood_request=br,
            is_read=False
        )
        
        return Response({
            "status": "approved & chat enabled",
            "request": BloodRequestSerializer(br).data
        })
        
    except Exception as e:
        return Response({"error": str(e)}, status=500)
    

# ===============================
# REJECT DONOR
# ===============================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reject_donor_request(request, request_id, donor_id):
    try:
        br = get_object_or_404(BloodRequest, id=request_id)
        donor = get_object_or_404(User, id=donor_id)
        
        # Check if requester is rejecting
        if request.user != br.requester:
            return Response({"error": "Only the requester can reject donors"}, status=403)
        
        # Add to rejected donors
        br.rejected_donors_by_requester.add(donor)
        br.status="Pending"
        br.accepted_count -= 1
        br.save()
        
        # ---------- UPDATE USER HISTORY ----------
        now = timezone.now()

        history = UserHistory.objects.filter(
            blood_request_id=br.id,
            blood_requester=request.user
        ).first()

        if history:
            history.last_updated_at_timestamp = now
            history.request_status = "Rejected by Requester"
            history.save()
        
        return Response({
            "status": "rejected",
            "request": BloodRequestSerializer(br).data
        })
        
    except Exception as e:
        return Response({"error": str(e)}, status=500)

# ===============================
# IGNORE REQUEST
# ===============================
   
# views.py - Fix for ignore request to return filtered data
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def ignore_blood_request(request, request_id):
    br = get_object_or_404(BloodRequest, id=request_id)
    br.request_ignored_by_donors.add(request.user)
    br.save()
    
    # Return updated dashboard data
    user = request.user
    my_requests = BloodRequest.objects.filter(requester=user)
    active_my_group = BloodRequest.objects.filter(
        blood_group=user.donorprofile.blood_group,
        donors=user
    ).exclude(
        Q(requester=user) |
        Q(request_ignored_by_donors=user)
    )
    
    active_other = BloodRequest.objects.filter(status="Pending").exclude(
        Q(requester=user) |
        Q(blood_group=user.donorprofile.blood_group) |
        Q(request_ignored_by_donors=user)
    )
    
    # ---------- UPDATE USER HISTORY ----------
    now = timezone.now()

    history = UserHistory.objects.filter(
        blood_request_id=br.id,
        blood_donor=request.user
    ).first()

    if history:
        history.last_updated_at_timestamp = now
        history.request_status = "Ignored by Donor"
        history.save()
    
    return Response({
        "my_requests": BloodRequestSerializer(my_requests, many=True).data,
        "active_my_group": BloodRequestSerializer(active_my_group, many=True).data,
        "active_other": BloodRequestSerializer(active_other, many=True).data
    })

# ===============================
# DELETE REQUEST
# ===============================
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_blood_request(request, request_id):
    br = get_object_or_404(BloodRequest, id=request_id, requester=request.user)
    helpers = HelpRequester.objects.filter(blood_request_id=br.id)
    
    # ---------- UPDATE ALL USER HISTORY ----------
    now = timezone.now()

    UserHistory.objects.filter(
        blood_request_id=br.id
    ).update(
        last_updated_at_timestamp=now,
        request_deleted=True,
    )
    
    helpers.delete()
    br.delete()
    return Response({"status": "deleted"})


# ===============================
# HELP FORM (FIXED) (WITH NOTIFICATION)
# ===============================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def help_form(request, sender_id, requester_id, request_id):
    try:
        print(f"🔍 Help form request - Sender: {sender_id}, Requester: {requester_id}, Request: {request_id}")
        print(f"📦 Request data: {request.data}")
        
        # Get the sender (current user - should match sender_id)
        if request.user.id != int(sender_id):
            return Response({"error": "Unauthorized access"}, status=403)
        
        # Get sender's profile
        sender_profile = get_object_or_404(DonorProfile, user_id=sender_id)
        
        # Get requester's profile - Note: requester_id should be the DonorProfile ID
        # But based on your URL pattern, requester_id is actually the User ID, not DonorProfile ID
        # Let's fix this: get the User first, then their DonorProfile
        requester_user = get_object_or_404(User, id=requester_id)
        requester_profile = get_object_or_404(DonorProfile, user=requester_user)
        
        # Get blood request
        blood_request = get_object_or_404(BloodRequest, id=request_id)
        
        # Check if help request already exists
        # Since blood_request is an IntegerField, we need to filter by blood_request_id
        existing_help = HelpRequester.objects.filter(
            blood_request_id=request_id,  # Use blood_request_id, not blood_request
            helper=sender_profile,
            requester=requester_profile
        ).exists()
        
        if existing_help:
            return Response({
                "error": "You have already submitted a help offer for this request"
            }, status=400)
        
        # Create help request
        help_request = HelpRequester.objects.create(
            blood_request_id=request_id,  # Store as integer ID, not object
            helper=sender_profile,
            requester=requester_profile,
            blood_group=request.data.get("blood_group", blood_request.blood_group),
            name=request.data.get("name", request.user.username),
            phone=request.data.get("phone", sender_profile.phone),
            message=request.data.get("message", "")
        )
        
        print(f"✅ Help request created: {help_request.id}")
        
        
            
        # CREATE NOTIFICATION FOR REQUESTER
        Notification.objects.create(
            user=requester_user,  # The requester gets notified
            notification_type='help_offer',
            title=f"New help offer for Request #{blood_request.id}",
            message=f"{request.user.username} offered to help: {request.data.get('message', '')[:100]}{'...' if len(request.data.get('message', '')) > 100 else ''}",
            sender=request.user,  # The helper
            blood_request=blood_request,
            is_read=False
        )
        
        # ---------- UPDATE USER HISTORY ----------
        histories = UserHistory.objects.filter(
            blood_request_id=request_id
        )

        if histories.exists():
            # 1️⃣ Check if any history is already tracking helpers
            tracking_history = histories.filter(traking_helpers=True).first()

            if tracking_history:
                # 2️⃣ Add helper to existing tracking object
                tracking_history.helpers.add(request.user)

            else:
                # 3️⃣ No tracking object exists → take first one
                history = histories.first()
                history.traking_helpers = True
                history.helpers.add(request.user)
                history.save()
            
        
        return Response({
            "status": "submitted",
            "help_request": HelpRequesterSerializer(help_request).data
        })
        
    except Exception as e:
        print(f"❌ Error in help_form: {str(e)}")
        import traceback
        traceback.print_exc()
        return Response({"error": str(e)}, status=500)

# ===============================
# CUSTOM BLOOD REQUEST
# ===============================
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def custom_blood_request(request):
    donors = DonorProfile.objects.exclude(latitude__isnull=True)
    filtered = []

    for donor in donors.filter(blood_group=request.data["blood_group"]):
        if haversine(
            request.data["patient_latitude"],
            request.data["patient_longitude"],
            donor.latitude,
            donor.longitude
        ) <= float(request.data["the_radius"]):
            filtered.append(donor)

    for donor in filtered:
        cbr = CustomBloodRequest.objects.create(
            requester=request.user,
            blood_group=request.data["blood_group"],
            detail_address=request.data["address"],
            contact_number=request.data["contact"],
            note=request.data.get("donation_note"),
            donation_date=request.data.get("donation_date"),
            donation_time=request.data.get("donation_time"),
            receiver_latitude=request.data["patient_latitude"],
            receiver_longitude=request.data["patient_longitude"]
        )
        cbr.donors.add(donor.user)

    return Response({"sent_to": len(filtered)})




# Extra get requests for testing purpose
@api_view(["GET"])
def all_blood_requests(request):
    requests = BloodRequest.objects.all().order_by("-id")
    return Response(BloodRequestSerializer(requests, many=True).data)



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def current_user(request):
    print("AUTH USER:", request.user)
    print("IS AUTH:", request.user.is_authenticated)

    if not request.user.is_authenticated:
        return Response({"error": "Not logged in"}, status=401)

    user = request.user
    profile = DonorProfileSerializer(user.donorprofile)

    return Response({
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "blood_group": profile.data.get("blood_group"),
        "phone": profile.data.get("phone"),
        "latitude": profile.data.get("latitude"),
        "longitude": profile.data.get("longitude"),
    })



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def all_users(request):
    users = User.objects.all()
    data = []

    for user in users:
        try:
            profile = user.donorprofile
            profile_data = DonorProfileSerializer(profile).data
        except:
            profile_data = {}

        data.append({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "blood_group": profile_data.get("blood_group"),
            "phone": profile_data.get("phone"),
            "latitude": profile_data.get("latitude"),
            "longitude": profile_data.get("longitude"),
        })

    return Response(data)


# verify email otp
@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def verify_otp(request):
    email = request.data.get("email")
    otp = request.data.get("otp")

    try:
        record = EmailOTP.objects.get(email=email, otp=otp)
    except EmailOTP.DoesNotExist:
        return Response({"error": "Invalid OTP"}, status=400)

    if record.is_expired():
        return Response({"error": "OTP expired"}, status=400)

    record.is_verified = True
    record.save()

    # 🔹 Activate user after OTP verification
    user = User.objects.filter(email=email).first()
    if user:
        user.is_active = True
        user.save()

    return Response({"message": "OTP verified. You can now log in."})



@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def activate_account(request):
    email = request.data.get("email")

    if not email:
        return Response({"error": "Email is required"}, status=400)

    user = User.objects.filter(email=email).first()

    if not user:
        return Response({"error": "Email not registered"}, status=404)

    if user.is_active:
        return Response({"message": "Account already active"}, status=200)

    otp = random.randint(100000, 999999)

    EmailOTP.objects.update_or_create(
        email=email,
        defaults={"otp": otp, "is_verified": False}
    )

    send_mail(
        subject="Activate Your Account",
        message=f"Your OTP is {otp}",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
    )

    return Response({"message": "OTP sent to your email"}, status=200)
    
@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def resend_otp(request):
    email = request.data.get("email")

    if not email:
        return Response({"error": "Email required"}, status=400)

    otp = str(random.randint(100000, 999999))

    EmailOTP.objects.update_or_create(
        email=email,
        defaults={
            "otp": otp,
            "created_at": timezone.now(),
            "is_verified": False
        }
    )

    send_mail(
        "Your OTP Code",
        f"Your OTP is {otp}. It expires in 3 minutes.",
        settings.DEFAULT_FROM_EMAIL,
        [email],
    )

    return Response({"message": "OTP resent successfully"})


# ===============================
# GET DONOR DETAILS
# ===============================
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_donor_details(request, donor_id):
    try:
        donor = get_object_or_404(User, id=donor_id)
        donor_profile = DonorProfile.objects.get(user=donor)
        
        return Response({
            "id": donor.id,
            "username": donor.username,
            "email": donor.email,
            "blood_group": donor_profile.blood_group,
            "phone": donor_profile.phone,
            "detailed_address": donor_profile.detailed_address,
            "latitude": donor_profile.latitude,
            "longitude": donor_profile.longitude
        })
        
    except Exception as e:
        return Response({"error": str(e)}, status=500)




@api_view(["POST"])
@permission_classes([AllowAny])
def forgot_password_view(request):
    email = request.data.get("email")

    if not email:
        return Response({"error": "Email is required"}, status=400)

    user = User.objects.filter(email=email).first()
    if not user:
        return Response({"error": "User with this email does not exist"}, status=404)

    otp = str(random.randint(100000, 999999))

    # Remove old OTPs
    PasswordResetOTP.objects.filter(user=user).delete()

    PasswordResetOTP.objects.create(user=user, otp=otp)

    send_mail(
        subject="Password Reset OTP",
        message=f"Your password reset OTP is: {otp}",
        from_email=None,  # uses DEFAULT_FROM_EMAIL
        recipient_list=[email],
        fail_silently=False,
    )

    return Response({"message": "OTP sent to your email"}, status=200)


@api_view(["POST"])
@permission_classes([AllowAny])
def verify_forgot_otp_view(request):
    email = request.data.get("email")
    otp = request.data.get("otp")

    if not email or not otp:
        return Response({"error": "Email and OTP required"}, status=400)

    user = User.objects.filter(email=email).first()
    if not user:
        return Response({"error": "Invalid email"}, status=404)

    otp_obj = PasswordResetOTP.objects.filter(user=user, otp=otp).first()
    if not otp_obj:
        return Response({"error": "Invalid OTP"}, status=400)

    return Response({"message": "OTP verified"}, status=200)


@api_view(["POST"])
@permission_classes([AllowAny])
def reset_password_view(request):
    email = request.data.get("email")
    otp = request.data.get("otp")
    new_password = request.data.get("new_password")
    confirm_password = request.data.get("confirm_password")

    if not all([email, otp, new_password, confirm_password]):
        return Response({"error": "All fields are required"}, status=400)

    if new_password != confirm_password:
        return Response({"error": "Passwords do not match"}, status=400)

    user = User.objects.filter(email=email).first()
    if not user:
        return Response({"error": "Invalid email"}, status=404)

    otp_obj = PasswordResetOTP.objects.filter(user=user, otp=otp).first()
    if not otp_obj:
        return Response({"error": "Invalid or expired OTP"}, status=400)

    # ✅ SET PASSWORD (NO RULES)
    user.set_password(new_password)
    user.save()

    # Delete OTP after use
    otp_obj.delete()

    return Response({"message": "Password reset successful"}, status=200)




def is_valid_value(value):
    """
    Returns True only if value should overwrite existing data
    """
    return value is not None and str(value).strip() != ""


@api_view(["PUT"])
@permission_classes([IsAuthenticated])
def edit_donor_profile_view(request):
    user = request.user
    profile, created = DonorProfile.objects.get_or_create(user=user)

    try:
        # ---------- USER FIELDS ----------
        username = request.data.get("username")
        first_name = request.data.get("first_name")
        last_name = request.data.get("last_name")

        old_username = user.username
        username_changed = False

        if is_valid_value(username) and username != user.username:
            if User.objects.filter(username=username).exists():
                return Response(
                    {"error": "Username already exists"},
                    status=400
                )
            user.username = username
            username_changed = True

        if is_valid_value(first_name):
            user.first_name = first_name

        if is_valid_value(last_name):
            user.last_name = last_name

        user.save()

        # ---------- UPDATE USER HISTORY (ONLY IF NEEDED) ----------
        if username_changed:
            UserHistory.objects.filter(
                blood_requester=user
            ).update(requester_username=user.username)

            UserHistory.objects.filter(
                blood_receiver=user
            ).update(receiver_username=user.username)

        # ---------- PROFILE FIELDS ----------
        phone = request.data.get("phone")
        detailed_address = request.data.get("detailed_address")
        latitude = request.data.get("latitude")
        longitude = request.data.get("longitude")

        if is_valid_value(phone):
            profile.phone = phone

        if is_valid_value(detailed_address):
            profile.detailed_address = detailed_address

        if latitude is not None:
            profile.latitude = latitude

        if longitude is not None:
            profile.longitude = longitude

        profile.save()

        return Response({
            "message": "Profile updated successfully",
            "data": {
                "username": user.username,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "phone": profile.phone,
                "detailed_address": profile.detailed_address,
                "latitude": profile.latitude,
                "longitude": profile.longitude,
            }
        }, status=200)

    except IntegrityError:
        return Response(
            {"error": "Username already exists"},
            status=400
        )

    except Exception as e:
        return Response(
            {"error": str(e)},
            status=500
        )

    
    
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_donor_profile_view(request):
    user = request.user
    profile, created = DonorProfile.objects.get_or_create(user=user)

    return Response({
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "blood_group": profile.blood_group,
        "phone": profile.phone,
        "detailed_address": profile.detailed_address,
        "latitude": profile.latitude,
        "longitude": profile.longitude,
    }, status=200)


def format_12h(dt):
    if not dt:
        return None

    # Convert UTC → local timezone (Asia/Dhaka)
    dt = timezone.localtime(dt)

    return dt.strftime("%b %d, %Y %I:%M %p")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_my_history_status_counts(request):
    user = request.user

    # ==========================================================
    # REQUESTER SIDE
    # ==========================================================

    requester_qs = UserHistory.objects.filter(
        blood_requester=user,
        request_deleted=False
    )

    requester_counts = requester_qs.values(
        "request_status"
    ).annotate(count=Count("id"))

    requester_created_active = UserHistory.objects.filter(
        blood_requester=user,
        request_status="Blood request created",
        request_deleted=False
    ).count()

    requester_created_deleted = UserHistory.objects.filter(
        blood_requester=user,
        request_status="Blood request created",
        request_deleted=True
    ).count()

    requester_help_received = (
        UserHistory.objects.filter(
            blood_requester=user,
            helpers__isnull=False
        )
        .distinct()
        .count()
    )

    # ✅ FIXED: last approved as requester
    requester_last_approved = (
        UserHistory.objects.filter(
            blood_requester=request.user,
            request_status="Approved by Requester",
            last_updated_at_timestamp__isnull=False
        )
        .order_by("-last_updated_at_timestamp")
        .values_list("last_updated_at_timestamp", flat=True)
        .first()
    )

    # ✅ Last blood request created
    last_request_created = (
        UserHistory.objects.filter(
            blood_requester=user
        )
        .order_by("-request_created_at_timestamp")
        .values_list("request_created_at_timestamp", flat=True)
        .first()
    )

    # ==========================================================
    # DONOR SIDE
    # ==========================================================

    donor_qs = UserHistory.objects.filter(
        helpers=user,
        request_deleted=False
    )

    donor_counts = donor_qs.values(
        "request_status"
    ).annotate(count=Count("id"))

    donor_helped_count = UserHistory.objects.filter(
        helpers=user
    ).distinct().count()

    # ✅ FIXED: last approved as donor
    donor_last_approved = (
        UserHistory.objects.filter(
            helpers=user
        )
        .order_by("-last_updated_at_timestamp")
        .values_list("last_updated_at_timestamp", flat=True)
        .first()
    )

    # ==========================================================
    # RESPONSE STRUCTURE
    # ==========================================================

    result = {
        "requester": {
            "created_active": requester_created_active,
            "created_deleted": requester_created_deleted,
            "accepted_waiting_approval": 0,
            "approved": 0,
            "rejected": 0,
            "ignored": 0,
            "help_received": requester_help_received,
            "last_approved_date": format_12h(requester_last_approved),
            "last_request_created": format_12h(last_request_created),
        },
        "donor": {
            "accepted_waiting_approval": 0,
            "approved": 0,
            "rejected": 0,
            "ignored": 0,
            "helped": donor_helped_count,
            "last_approved_date": format_12h(donor_last_approved),
        }
    }

    status_map = {
        "Accepted By Donor, Waiting for requester approval": "accepted_waiting_approval",
        "Approved by Requester": "approved",
        "Rejected by Requester": "rejected",
        "Ignored by Donor": "ignored",
    }

    for item in requester_counts:
        key = status_map.get(item["request_status"])
        if key:
            result["requester"][key] = item["count"]

    for item in donor_counts:
        key = status_map.get(item["request_status"])
        if key:
            result["donor"][key] = item["count"]

    return Response({
        "success": True,
        "user_id": user.id,
        "counts": result
    })