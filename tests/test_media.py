import unittest
from unittest.mock import MagicMock
from ig.media import fetch_video


class MediaRedirectTests(unittest.TestCase):
    def test_instagram_redirect_is_followed(self):
        session = MagicMock()
        redirect = MagicMock(status_code=302, headers={'Location':'https://video.cdninstagram.com/reel.mp4'})
        video = MagicMock(status_code=200)
        session.get.side_effect = [redirect, video]
        self.assertIs(fetch_video(session, 'https://video.fbcdn.net/reel'), video)
        self.assertEqual(session.get.call_count, 2)
        redirect.close.assert_called_once()

    def test_external_redirect_is_not_followed(self):
        session = MagicMock()
        session.get.return_value = MagicMock(status_code=302, headers={'Location':'http://localhost/secret'})
        with self.assertRaises(ValueError):
            fetch_video(session, 'https://video.fbcdn.net/reel')
        self.assertEqual(session.get.call_count, 1)


class AndroidPlaybackTests(unittest.TestCase):
    def test_seek_second_slide_with_expired_url(self):
        import io
        from unittest.mock import patch
        from ig import server

        handler = server.Handler.__new__(server.Handler)
        handler.path = '/playback/album01/1'
        handler.headers = {'Range': 'bytes=4-7'}
        handler.wfile = io.BytesIO()
        handler.send_response = MagicMock()
        handler.send_header = MagicMock()
        handler.end_headers = MagicMock()
        expired = MagicMock(status_code=403)
        video = MagicMock(status_code=206, headers={'Content-Length':'4', 'Content-Range':'bytes 4-7/12'})
        video.iter_content.return_value = [b'ab', b'cd']
        urls = ['https://video.cdninstagram.com/' + part for part in ('old', 'fresh')]
        posts = [{'slides':[{'image':'photo'}, {'video':url}]} for url in urls]
        with patch.object(server.config, 'ANDROID', True), \
                patch.object(server.REELS, 'media', side_effect=posts) as media, \
                patch.object(server.cr, 'Session') as session:
            get = session.return_value.__enter__.return_value.get
            get.side_effect = [expired, video]
            handler.do_GET()
        media.assert_called_with('album01', refresh=True)
        self.assertEqual([call.args[0] for call in get.call_args_list], urls)
        self.assertEqual(get.call_args.kwargs['headers'], handler.headers)
        handler.send_response.assert_called_once_with(206)
        handler.send_header.assert_any_call('Content-Range', 'bytes 4-7/12')
        self.assertEqual(handler.wfile.getvalue(), b'abcd')
        expired.close.assert_called_once()
        video.close.assert_called_once()
