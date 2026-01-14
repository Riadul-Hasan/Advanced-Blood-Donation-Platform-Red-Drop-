# donors/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path("signup/", views.signup),
    path("verify-otp/", views.verify_otp),
    path("resend-otp/", views.resend_otp),
    path("activate-account/", views.activate_account),
    path("login/", views.login_view),
    path("logout/", views.logout_view),
    path("dashboard/", views.dashboard),
    path("update-location/", views.update_location),
    path("search-blood/", views.search_blood),
    path("accept-blood-request/<int:request_id>/", views.accept_blood_request),
    path("ignore-blood-request/<int:request_id>/", views.ignore_blood_request),
    path("approve-blood-request/<int:request_id>/<int:donor_id>/", views.approve_blood_request),
    path("reject-donor-request/<int:request_id>/<int:donor_id>/", views.reject_donor_request),
    path("delete-blood-request/<int:request_id>/", views.delete_blood_request),
    path("help-form/<int:sender_id>/<int:requester_id>/<int:request_id>/", views.help_form),
    path("custom-blood-request/", views.custom_blood_request),
    
    # Extra get requests for testing purpose
    path("change-password/", views.change_password_view, name="change-password"),
    path("bloodrequest/", views.all_blood_requests),
    path("current-user/", views.current_user),
    path("all-users/", views.all_users, name="all-users"),
    path('get-donor-details/<int:donor_id>/', views.get_donor_details, name='get_donor_details'),
    path("forgot-password/", views.forgot_password_view),
    path("verify-forgot-otp/", views.verify_forgot_otp_view),
    path("reset-password/", views.reset_password_view),
    path(
        "user-history/my-status-counts/",
        views.get_my_history_status_counts,
        name="my-user-history-status-counts"
    ),
    
    # Edit Profile
    path("profile/", views.get_donor_profile_view),
    path("profile/edit/", views.edit_donor_profile_view),

]


