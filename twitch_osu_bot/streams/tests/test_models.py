# -*- coding: utf-8 -*-
from unittest.mock import MagicMock, patch

from ossapi.enums import RankStatus
from test_plus.test import TestCase

from ...users.tests.factories import UserFactory
from ..models import TwitchUser
from .factories import BotOptionsFactory


class TestTwitchUser(TestCase):
    def setUp(self):
        self.user = UserFactory()

    @patch("twitch_osu_bot.streams.models.TwitchApi.from_user")
    def test_update_or_create(self, mock_from_user):
        # example GET_USERS response from Twitch Helix API docs
        data = {
            "id": "44322889",
            "login": "dallas_login",
            "display_name": "Dallas Display",
            "type": "staff",
            "broadcaster_type": "",
            "description": "Just a gamer playing games and chatting. :)",
            "profile_image_url": "https://static-cdn.jtvnw.net/jtv_user_pictures/dallas-profile_image-1a2c906ee2c35f12-300x300.png",
            "offline_image_url": "",
            "view_count": 0,
            "created_at": "2013-06-03T19:12:02Z",
        }

        api = MagicMock()
        api.get_user = MagicMock(return_value=data)
        mock_from_user.return_value = api
        twitch_user = TwitchUser.update_or_create(self.user)
        self.assertEqual(twitch_user.twitch_id, 44322889)
        self.assertEqual(twitch_user.login, "dallas_login")
        self.assertEqual(twitch_user.user.username, "Dallas Display")
        self.assertEqual(twitch_user.channel_name, "dallas_login")
        self.assertEqual(twitch_user.logo, data["profile_image_url"])

    def test_channel_name_fallback_when_login_blank(self):
        twitch_user = TwitchUser.objects.create(
            user=self.user, twitch_id=12345, login=""
        )
        self.assertEqual(twitch_user.channel_name, self.user.username)

    def test_user_detail_template_uses_channel_login(self):
        from types import SimpleNamespace

        from django.template.loader import render_to_string
        from django.test import RequestFactory

        self.user.username = "Display Name"
        self.user.save()
        twitch_user = TwitchUser.objects.create(
            user=self.user, twitch_id=12345, login="real_channel_login"
        )
        bot_options = BotOptionsFactory(twitch_user=twitch_user)
        twitch_user.bot_options = bot_options
        user_stub = SimpleNamespace(
            username=self.user.username,
            is_authenticated=True,
            osu_username=None,
            twitch_user=twitch_user,
        )
        request = RequestFactory().get("/profile/")
        request.user = user_stub
        html = render_to_string(
            "users/user_detail.html",
            {"object": user_stub, "request": request},
        )
        self.assertIn("https://www.twitch.tv/real_channel_login", html)
        self.assertIn("twitch.tv/real_channel_login", html)
        self.assertNotIn("twitch.tv/Display Name", html)


class TestBotOptions(TestCase):
    def setUp(self):
        self.bot_options = BotOptionsFactory()

    def test_allowed_status_list(self):
        self.assertEqual(
            self.bot_options.allowed_status_list,
            [RankStatus.ranked, RankStatus.approved],
        )
