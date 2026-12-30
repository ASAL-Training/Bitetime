from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from apps.users.permissions import IsStaff

from .serializers import UploadLinkRequestSerializer, UploadLinkSerializer
from .services import request_upload_link


class UploadLinkView(generics.GenericAPIView):
    """
    Staff only: get a temporary link to upload a large file (MP4 or WebM video, or PDF).

    Then send the file straight to the storage: PUT it to `url` with the given `headers`.
    """

    serializer_class = UploadLinkRequestSerializer
    permission_classes = [IsStaff]

    @extend_schema(
        responses={
            201: UploadLinkSerializer,
            503: OpenApiResponse(description="`storage_not_configured`"),
        }
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link, url = request_upload_link(user=request.user, **serializer.validated_data)
        data = {
            "url": url,
            "method": "PUT",
            "headers": {"Content-Type": link.content_type},
            "key": link.key,
            "expires_at": link.expires_at,
        }
        return Response(UploadLinkSerializer(data).data, status=status.HTTP_201_CREATED)
