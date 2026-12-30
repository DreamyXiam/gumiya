# -*- coding: utf-8 -*-
from allauth.account.forms import UserForm
from django import forms
from django.utils.translation import gettext_lazy as _

from .models import OsuUsername


class SetOsuUsernameForm(UserForm):
    username = forms.CharField(
        label=_("Osu! username"),
        max_length=255,
        required=True,
        help_text=(
            "Matching is case-insensitive during verification and spaces are "
            "automatically replaced with underscores (_)."
        ),
    )

    def clean_username(self):
        value = OsuUsername.objects.normalize_username(self.cleaned_data["username"])
        try:
            osu_username = OsuUsername.objects.get_by_username(value)
            if osu_username.user == self.user:
                raise forms.ValidationError(
                    _("This Osu! username is already linked to your account.")
                )
            else:
                raise forms.ValidationError(
                    _("This Osu! username is already linked to another account.")
                )
        except OsuUsername.DoesNotExist:
            pass
        return value

    def save(self, request):
        return OsuUsername.objects.set_username(
            request, request.user, self.cleaned_data["username"], message=True
        )
