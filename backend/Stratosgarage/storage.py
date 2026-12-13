"""Minimal Django storage backend that keeps uploaded images on Cloudinary."""
import posixpath
import uuid

import cloudinary
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class CloudinaryMediaStorage(Storage):
    """The stored name is '<public_id>.<format>', e.g. 'stratos-garage/products/ab12.jpg'."""

    def __init__(self):
        # Parsed here rather than read from os.environ so a value in .env works too.
        config = cloudinary.Config()
        config._load_from_url(settings.CLOUDINARY_URL)
        self.options = {
            'cloud_name': config.cloud_name,
            'api_key': config.api_key,
            'api_secret': config.api_secret,
        }

    def _save(self, name, content):
        folder = posixpath.join(settings.CLOUDINARY_FOLDER, posixpath.dirname(name))
        if hasattr(content, 'seek'):
            content.seek(0)
        result = cloudinary.uploader.upload(
            getattr(content, 'file', content),
            public_id=posixpath.join(folder, uuid.uuid4().hex),
            resource_type='image',
            **self.options,
        )
        return f"{result['public_id']}.{result['format']}"

    def _open(self, name, mode='rb'):
        raise NotImplementedError('Cloudinary files are read through their URL.')

    def delete(self, name):
        if name:
            cloudinary.uploader.destroy(posixpath.splitext(name)[0], **self.options)

    def exists(self, name):
        return False  # every upload gets a unique id

    def get_available_name(self, name, max_length=None):
        return name

    def url(self, name):
        url, _ = cloudinary.utils.cloudinary_url(
            name, secure=True, cloud_name=self.options['cloud_name'],
        )
        return url
