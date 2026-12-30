# -*- coding: utf-8 -*-
import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

from django.test import TransactionTestCase
from test_plus.test import TestCase

from ...irc.bancho import GumiyaBanchoPlugin
from ..forms import SetOsuUsernameForm
from ..models import OsuUsername, OsuUsernameConfirmation
from .factories import OsuUsernameFactory, UserFactory


class TestOsuUsernameMatching(TestCase):
    def test_normalize_and_set_username_replaces_spaces(self):
        user = UserFactory()
        request = MagicMock()
        osu_user = OsuUsername.objects.set_username(
            request, user, "  My Cool Name  ", message=False
        )
        self.assertEqual(osu_user.username, "My_Cool_Name")

    def test_get_by_username_is_case_and_space_insensitive(self):
        osu_user = OsuUsernameFactory(username="Cookiezi_Fan")
        self.assertEqual(
            OsuUsername.objects.get_by_username("cookiezi fan"), osu_user
        )
        self.assertEqual(
            OsuUsername.objects.get_by_username("COOKIEZI_FAN"), osu_user
        )

    def test_form_rejects_case_and_space_duplicate(self):
        owner = UserFactory()
        other = UserFactory()
        OsuUsernameFactory(user=owner, username="My_Player")

        form_other = SetOsuUsernameForm(data={"username": "my player"})
        form_other.user = other
        self.assertFalse(form_other.is_valid())
        self.assertIn("username", form_other.errors)

        form_same = SetOsuUsernameForm(data={"username": "MY PLAYER"})
        form_same.user = owner
        self.assertFalse(form_same.is_valid())
        self.assertIn("already linked to your account", str(form_same.errors))


class TestBanchoVerifyAsync(TransactionTestCase):
    def test_bancho_verify_matches_case_insensitively_and_updates_canonical_nick(self):
        osu_user = OsuUsernameFactory(username="my_cool_player", verified=False)
        confirmation = OsuUsernameConfirmation.create(osu_user)

        plugin = object.__new__(GumiyaBanchoPlugin)
        plugin.bot = MagicMock()
        mask = SimpleNamespace(nick="My_Cool_Player")

        asyncio.run(
            plugin.verify(
                mask=mask,
                target="gumiya",
                args={"<verification_code>": confirmation.key},
            )
        )

        osu_user.refresh_from_db()
        self.assertTrue(osu_user.verified)
        self.assertEqual(osu_user.username, "My_Cool_Player")
        plugin.bot.privmsg.assert_called_once_with(
            "My_Cool_Player", "Congratulations, you are now verified."
        )
