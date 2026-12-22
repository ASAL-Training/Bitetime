from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.authtoken.models import Token
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from services.storage import storage_service

from .models import Profile
from .serializers import (
    AvatarUploadSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserSerializer,
)

TokenResponse = inline_serializer("Token", {"token": serializers.CharField()})


class RegisterView(generics.CreateAPIView):
    """Create an account. Log in afterwards to get a token."""

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class LoginView(generics.GenericAPIView):
    """Exchange username + password for a token. Send it as `Authorization: Token <token>`."""

    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    @extend_schema(responses=TokenResponse)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token, _ = Token.objects.get_or_create(user=serializer.validated_data["user"])
        return Response({"token": token.key})


class LogoutView(generics.GenericAPIView):
    """Delete the current token. The client must log in again to get a new one."""

    serializer_class = None

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(generics.GenericAPIView):
    """Change the password. The old token stops working; a new one is returned."""

    serializer_class = ChangePasswordSerializer

    @extend_schema(responses=TokenResponse)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        return Response({"token": token.key})


class MeView(generics.RetrieveAPIView):
    """Returns the logged-in user."""

    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class ProfileView(generics.RetrieveUpdateAPIView):
    """GET or PATCH the logged-in user's profile. It is created on first use."""

    serializer_class = ProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        profile, _ = Profile.objects.get_or_create(user=self.request.user)
        return profile


class ProfileAvatarView(generics.GenericAPIView):
    """Upload (PUT, multipart form) or remove (DELETE) the logged-in user's avatar."""

    serializer_class = AvatarUploadSerializer
    parser_classes = [MultiPartParser]

    def get_profile(self):
        profile, _ = Profile.objects.get_or_create(user=self.request.user)
        return profile

    @extend_schema(responses=ProfileSerializer)
    def put(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = self.get_profile()

        old_avatar = profile.avatar
        profile.avatar = storage_service.upload(serializer.validated_data["avatar"], "avatars")
        profile.save(update_fields=["avatar", "updated_at"])
        storage_service.delete(old_avatar)

        return Response(ProfileSerializer(profile, context={"request": request}).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request):
        profile = self.get_profile()
        storage_service.delete(profile.avatar)
        profile.avatar = ""
        profile.save(update_fields=["avatar", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)
