from django.conf import settings
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from users.email_utils import dispatch_contact_email


class ContactRateThrottle(AnonRateThrottle):
    scope = 'contact'


class ContactSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    message = serializers.CharField(max_length=4000)


class ContactView(APIView):
    """POST /api/contact/ — forwards the contact form to CONTACT_EMAIL."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ContactRateThrottle]

    def post(self, request):
        serializer = ContactSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dispatch_contact_email(settings.CONTACT_EMAIL, **serializer.validated_data)
        return Response({'message': 'Message sent.'}, status=status.HTTP_202_ACCEPTED)
