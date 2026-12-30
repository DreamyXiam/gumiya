# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import MagicMock

from django.template.loader import render_to_string
from django.test import RequestFactory
from gumiyabot.twitch import BeatmapValidationError
from ossapi.enums import RankStatus
from test_plus.test import TestCase

from ...irc.twitch import GumiyaTwitchPlugin
from ..forms import BotOptionsForm
from .factories import BotOptionsFactory


class TestOptionalStarRatingLimits(TestCase):
    def setUp(self):
        self.bot_options = BotOptionsFactory()

    def _base_form_data(self, min_stars="", max_stars=""):
        return {
            "enabled": 1,
            "subs_only": 0,
            "beatmap_allowed_status": [RankStatus.RANKED.value],
            "beatmap_min_stars": min_stars,
            "beatmap_max_stars": max_stars,
        }

    def test_form_allows_blank_max_stars(self):
        form = BotOptionsForm(
            data=self._base_form_data(min_stars="4.5", max_stars=""),
            instance=self.bot_options,
        )
        self.assertTrue(form.is_valid(), form.errors)
        updated = form.save()
        self.assertEqual(updated.beatmap_min_stars, 4.5)
        self.assertIsNone(updated.beatmap_max_stars)

    def test_form_allows_blank_min_and_max_stars(self):
        form = BotOptionsForm(
            data=self._base_form_data(min_stars="", max_stars=""),
            instance=self.bot_options,
        )
        self.assertTrue(form.is_valid(), form.errors)
        updated = form.save()
        self.assertIsNone(updated.beatmap_min_stars)
        self.assertIsNone(updated.beatmap_max_stars)

    def test_form_rejects_min_gte_max_when_both_set(self):
        form = BotOptionsForm(
            data=self._base_form_data(min_stars="6.0", max_stars="5.0"),
            instance=self.bot_options,
        )
        self.assertFalse(form.is_valid())

    def test_validate_beatmaps_with_none_max_stars(self):
        plugin = object.__new__(GumiyaTwitchPlugin)
        plugin.bot = MagicMock()
        self.bot_options.beatmap_min_stars = 4.0
        self.bot_options.beatmap_max_stars = None

        mapset = SimpleNamespace(artist="Artist", title="Title", creator="Mapper")
        high_sr_map = SimpleNamespace(status=RankStatus.RANKED, version="Insane")
        high_sr_diff = SimpleNamespace(star_rating=12.5)
        low_sr_map = SimpleNamespace(status=RankStatus.RANKED, version="Easy")
        low_sr_diff = SimpleNamespace(star_rating=2.0)

        self.assertEqual(
            plugin.validate_beatmaps(
                [(high_sr_map, high_sr_diff)], mapset, options=self.bot_options
            ),
            [(high_sr_map, high_sr_diff)],
        )
        with self.assertRaisesRegex(BeatmapValidationError, "at least 4 ★"):
            plugin.validate_beatmaps(
                [(low_sr_map, low_sr_diff)], mapset, options=self.bot_options
            )

    def test_validate_beatmaps_with_none_min_stars(self):
        plugin = object.__new__(GumiyaTwitchPlugin)
        plugin.bot = MagicMock()
        self.bot_options.beatmap_min_stars = None
        self.bot_options.beatmap_max_stars = 6.0

        mapset = SimpleNamespace(artist="Artist", title="Title", creator="Mapper")
        high_sr_map = SimpleNamespace(status=RankStatus.RANKED, version="Extra")
        high_sr_diff = SimpleNamespace(star_rating=7.5)
        low_sr_map = SimpleNamespace(status=RankStatus.RANKED, version="Normal")
        low_sr_diff = SimpleNamespace(star_rating=1.0)

        self.assertEqual(
            plugin.validate_beatmaps(
                [(low_sr_map, low_sr_diff)], mapset, options=self.bot_options
            ),
            [(low_sr_map, low_sr_diff)],
        )
        with self.assertRaisesRegex(BeatmapValidationError, "at most 6 ★"):
            plugin.validate_beatmaps(
                [(high_sr_map, high_sr_diff)], mapset, options=self.bot_options
            )

    def test_validate_beatmaps_with_no_limits(self):
        plugin = object.__new__(GumiyaTwitchPlugin)
        plugin.bot = MagicMock()
        self.bot_options.beatmap_min_stars = None
        self.bot_options.beatmap_max_stars = None

        mapset = SimpleNamespace(artist="Artist", title="Title", creator="Mapper")
        beatmap = SimpleNamespace(status=RankStatus.RANKED, version="God")
        diff = SimpleNamespace(star_rating=99.0)
        self.assertEqual(
            plugin.validate_beatmaps(
                [(beatmap, diff)], mapset, options=self.bot_options
            ),
            [(beatmap, diff)],
        )

    def test_user_detail_template_renders_no_limit(self):
        user = self.bot_options.twitch_user.user
        self.bot_options.beatmap_min_stars = None
        self.bot_options.beatmap_max_stars = None
        self.bot_options.save()

        user_stub = SimpleNamespace(
            username=user.username,
            is_authenticated=True,
            osu_username=SimpleNamespace(username="test_osu", verified=True),
            twitch_user=self.bot_options.twitch_user,
        )
        request = RequestFactory().get("/profile/")
        request.user = user_stub
        html = render_to_string(
            "users/user_detail.html",
            {"object": user_stub, "request": request},
        )
        self.assertEqual(html.count("No limit"), 2)
