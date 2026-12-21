from io import BytesIO

from django.core.files.base import ContentFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from files.models import EncodeProfile, Encoding, Media, MediaPermission, VideoDownloadStats
from files.tests import create_account


@override_settings(ALLOWED_MEDIA_UPLOAD_TYPES=["video"], SHOW_ORIGINAL_MEDIA=True)
class VideoDownloadTest(TestCase):
    def setUp(self):
        self.owner = create_account()
        self.other = create_account()
        self.video = self.create_video(self.owner, "public")
        self.private_video = self.create_video(self.owner, "private")
        self.profile = EncodeProfile.objects.create(name="web", extension="mp4", resolution=720, codec="h264")

    def create_video(self, user, state):
        video = Media(user=user, state=state, title="Example Clip", media_type="video", encoding_status="success")
        video.friendly_token = video.uid.hex
        video.media_file.save("example.mp4", ContentFile(b"original"), save=False)
        Media.objects.bulk_create([video])
        self.addCleanup(video.media_file.delete, save=False)
        return video

    def add_cover(self, video, field="poster", color="blue"):
        image = BytesIO()
        Image.new("RGB", (4, 4), color=color).save(image, format="JPEG")
        cover = getattr(video, field)
        cover.save("poster.jpg", ContentFile(image.getvalue()), save=False)
        Media.objects.filter(pk=video.pk).update(**{field: cover.name})
        self.addCleanup(cover.delete, save=False)
        with cover.storage.open(cover.name, "rb") as file:
            return file.read()

    def add_encoding(self, video, **fields):
        encoding = Encoding(media=video, profile=self.profile, status="success", progress=100, **fields)
        encoding.media_file.save("encoded.mp4", ContentFile(b"encoding"), save=False)
        Encoding.objects.bulk_create([encoding])
        self.addCleanup(encoding.media_file.delete, save=False)
        return encoding

    def url(self, video, name="download_video"):
        return reverse(name, kwargs={"friendly_token": video.friendly_token})

    def assert_attachment(self, response, data):
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Disposition"].startswith("attachment;"))
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), data)

    def test_original_and_encoding_each_count_one_start(self):
        url = self.url(self.video)
        encoding = self.add_encoding(self.video)

        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.head(url).status_code, 405)
        self.assert_attachment(self.client.post(url, {"variant": "original"}), b"original")
        self.assert_attachment(self.client.post(url, {"variant": str(encoding.pk)}), b"encoding")

        self.assertEqual(VideoDownloadStats.objects.get(media=self.video).starts, 2)

    def test_cover_is_the_uploaded_poster_and_does_not_count_as_a_video(self):
        generated_bytes = self.add_cover(self.video)
        cover_bytes = self.add_cover(self.video, "uploaded_poster", color="red")
        self.assertNotEqual(generated_bytes, cover_bytes)

        response = self.client.get(self.url(self.video, "download_video_cover"))

        self.assert_attachment(response, cover_bytes)
        self.assertEqual(response["Content-Disposition"], 'attachment; filename="example-clip-cover.jpg"')
        self.assertFalse(VideoDownloadStats.objects.exists())

    def test_private_download_requires_watch_permission(self):
        download = self.url(self.private_video)
        cover = self.url(self.private_video, "download_video_cover")
        cover_bytes = self.add_cover(self.private_video)

        self.assertEqual(self.client.post(download, {"variant": "original"}).status_code, 403)
        self.assertEqual(self.client.get(cover).status_code, 403)

        self.client.force_login(self.other)
        self.assertEqual(self.client.post(download, {"variant": "original"}).status_code, 403)
        self.assertEqual(self.client.get(cover).status_code, 403)
        self.assertFalse(VideoDownloadStats.objects.exists())

        MediaPermission.objects.create(owner_user=self.owner, user=self.other, media=self.private_video, permission="viewer")
        self.assert_attachment(self.client.post(download, {"variant": "original"}), b"original")
        self.assert_attachment(self.client.get(cover), cover_bytes)

        self.client.force_login(self.owner)
        self.assert_attachment(self.client.post(download, {"variant": "original"}), b"original")
        self.assertEqual(VideoDownloadStats.objects.get(media=self.private_video).starts, 2)

    def test_unavailable_variants_and_unknown_media_do_not_count(self):
        url = self.url(self.video)
        unrelated_encoding = self.add_encoding(self.private_video)
        chunk_encoding = self.add_encoding(self.video, chunk=True)

        for variant in ("", "other", str(unrelated_encoding.pk), str(chunk_encoding.pk), "999999999999999999"):
            with self.subTest(variant=variant):
                self.assertEqual(self.client.post(url, {"variant": variant}).status_code, 404)

        self.assertEqual(self.client.post(reverse("download_video", kwargs={"friendly_token": "unknown"}), {"variant": "original"}).status_code, 404)
        self.assertEqual(self.client.get(self.url(self.video, "download_video_cover")).status_code, 404)
        self.assertFalse(VideoDownloadStats.objects.exists())

    @override_settings(SHOW_ORIGINAL_MEDIA=False)
    def test_hidden_original_does_not_count(self):
        self.assertEqual(self.client.post(self.url(self.video), {"variant": "original"}).status_code, 404)
        self.assertFalse(VideoDownloadStats.objects.exists())

    def test_disabled_downloads_and_missing_csrf_are_rejected(self):
        url = self.url(self.video)
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(url, {"variant": "original"}).status_code, 403)

        Media.objects.filter(pk=self.video.pk).update(allow_download=False)
        self.assertEqual(self.client.post(url, {"variant": "original"}).status_code, 403)
        self.assertEqual(self.client.get(self.url(self.video, "download_video_cover")).status_code, 403)
        self.assertFalse(VideoDownloadStats.objects.exists())
