from rest_framework import serializers

from .services import FILE_TYPES, MB


class UploadLinkRequestSerializer(serializers.Serializer):
    """The file that staff want to upload."""

    content_type = serializers.ChoiceField(choices=list(FILE_TYPES))
    size = serializers.IntegerField(min_value=1, help_text="Exact file size in bytes.")

    def validate(self, data):
        max_size = FILE_TYPES[data["content_type"]].max_size
        if data["size"] > max_size:
            raise serializers.ValidationError(
                {"size": [f"File is too large. Maximum size is {max_size // MB} MB."]}
            )
        return data


class UploadLinkSerializer(serializers.Serializer):
    """How to upload it: send the file as the body of `method` `url`, with these headers."""

    url = serializers.CharField()
    method = serializers.CharField()
    headers = serializers.DictField(child=serializers.CharField())
    key = serializers.CharField(help_text="Where the file is stored in the bucket.")
    expires_at = serializers.DateTimeField()
