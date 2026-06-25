# yourapp/middleware.py

from asgiref.sync import sync_to_async

class UpdateLastSeenMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.user.is_authenticated:
            self.update_last_seen(request.user.id)

        return response

    @sync_to_async
    def update_last_seen(self, user_id):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        User.objects.filter(id=user_id).update(last_login=timezone.now())



##from django.utils import timezone
##from datetime import timedelta

##class UpdateLastSeenMiddleware:
##    def __init__(self, get_response):
##        self.get_response = get_response

##    def __call__(self, request):
##        response = self.get_response(request)
##        if request.user.is_authenticated:
##            request.user.last_login = timezone.now()
##            request.user.save(update_fields=['last_login'])
##        return response

