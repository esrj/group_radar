from django.contrib import admin
from .models import LineUser,LineGroup,WatchService,GroupMember,Message

admin.site.register(LineUser)
admin.site.register(LineGroup)
admin.site.register(WatchService)
admin.site.register(GroupMember)
admin.site.register(Message)


