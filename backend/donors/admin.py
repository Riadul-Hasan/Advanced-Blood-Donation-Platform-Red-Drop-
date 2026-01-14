from django.contrib import admin
from .models import DonorProfile, BloodRequest, DonationHistory, HelpRequester, CustomBloodRequest, UserHistory
# Register your models here.


admin.site.register(DonorProfile)
admin.site.register(BloodRequest)
admin.site.register(DonationHistory)
admin.site.register(HelpRequester)
admin.site.register(CustomBloodRequest)
admin.site.register(UserHistory)
