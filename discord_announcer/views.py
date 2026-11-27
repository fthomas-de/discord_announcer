"""App Views"""

# Django
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.handlers.wsgi import WSGIRequest
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

# Alliance Auth
from allianceauth.eveonline.models import EveCorporationInfo
from allianceauth.services.hooks import get_extension_logger

# Third Party
from esi.errors import TokenError
from esi.exceptions import HTTPClientError

from discord_announcer import __version__
from discord_announcer.discord_bot import discord_bot_active, send_message_to_discord
from discord_announcer.forms import (
    CORPORATION_DATALIST_ID,
    AnnouncerConfigFormSet,
    AnnouncerConfigReadOnlyFormSet,
)
from discord_announcer.models import AnnouncerConfig
from discord_announcer.selects import get_corp_transaction_token, get_latest_transaction, get_transactions
from discord_announcer.utilities import describe_source, format_sales, transaction_words

logger = get_extension_logger(__name__)

# Seconds a user waits between two clicks of the same button. Both buttons
# call ESI once per row in the request, one of them posts to Discord.
BUTTON_COOLDOWN = 60


@login_required
@permission_required("discord_announcer.basic_access", raise_exception=True)
def index(request: WSGIRequest) -> HttpResponse:
    """Manage the announcer configurations (corporation, division, channel,
    interval) that the scheduled task reads; without manage_configs, only show them."""

    queryset = AnnouncerConfig.objects.select_related("corporation")
    can_manage = request.user.has_perm("discord_announcer.manage_configs")

    if not can_manage:
        if request.method == "POST":
            raise PermissionDenied

        formset = AnnouncerConfigReadOnlyFormSet(queryset=queryset, form_kwargs={"read_only": True})
    elif request.method == "POST":
        formset = AnnouncerConfigFormSet(request.POST, queryset=queryset)

        if formset.is_valid():
            formset.save()
            messages.success(request, _("Configuration saved."))

            return redirect("discord_announcer:index")
    else:
        formset = AnnouncerConfigFormSet(queryset=queryset)

    context = {
        "title": _("Discord Announcer"),
        "version": __version__,
        "can_manage": can_manage,
        "formset": formset,
        "corporation_datalist_id": CORPORATION_DATALIST_ID,
        "corporations": EveCorporationInfo.objects.order_by("corporation_name").values_list(
            "corporation_name", "corporation_ticker"
        ),
    }

    return render(request, "discord_announcer/index.html", context)


def _describe_failure(config: AnnouncerConfig, token, error: Exception) -> str:
    """What went wrong reading the wallet, in words an admin can act on."""
    names = {"name": config.name, "character": token.character_name}

    if isinstance(error, HTTPClientError) and error.status_code == 403:
        return _(
            "%(name)s: ESI refused the token of %(character)s. The character needs "
            "one of the in-game roles CEO, Director, Accountant or Junior Accountant."
        ) % names

    if isinstance(error, TokenError):
        return _(
            "%(name)s: the token of %(character)s is no longer valid. Add it again "
            "by logging in with that character."
        ) % names

    logger.exception(f"[discord_announcer] Reading the wallet for '{config.name}' failed")

    return _("%(name)s: reading the wallet as %(character)s failed: %(error)s") % {
        **names,
        "error": error,
    }


def _missing_token(config: AnnouncerConfig) -> str:
    return _(
        "%(name)s: no character of %(corporation)s has a token with the wallet and "
        "roles scopes and one of the in-game roles CEO, Director, Accountant or "
        "Junior Accountant."
    ) % {"name": config.name, "corporation": config.corporation.corporation_name}


def _cooling_down(request: WSGIRequest, button: str) -> bool:
    """True, with a message, if the user clicked this button within the cooldown."""

    # add() only writes a key that is not there yet, so the first click wins
    if cache.add(f"discord_announcer:{button}:{request.user.pk}", True, timeout=BUTTON_COOLDOWN):
        return False

    messages.warning(
        request,
        _("Please wait %(seconds)d seconds between two clicks of this button.") % {"seconds": BUTTON_COOLDOWN},
    )

    return True


@login_required
@permission_required(["discord_announcer.basic_access", "discord_announcer.manage_configs"], raise_exception=True)
@require_POST
def check_tokens(request: WSGIRequest) -> HttpResponse:
    """Read every saved configuration's wallet once, the way the task does, without posting."""

    if _cooling_down(request, "check_tokens"):
        return redirect("discord_announcer:index")

    configs = AnnouncerConfig.objects.select_related("corporation").order_by("name")

    if not configs:
        messages.info(request, _("There are no saved configurations to check."))

    for config in configs:
        token = get_corp_transaction_token(config.corporation.corporation_id)

        if not token:
            messages.error(request, _missing_token(config))
            continue

        try:
            # bypass the cache, a cached answer would not prove the token still works
            get_transactions(config.corporation.corporation_id, config.division, token=token, use_cache=False)
        except Exception as error:
            messages.error(request, _describe_failure(config, token, error))
        else:
            messages.success(
                request,
                _("%(name)s: OK, the wallet is read as %(character)s.")
                % {"name": config.name, "character": token.character_name},
            )

    return redirect("discord_announcer:index")


@login_required
@permission_required(["discord_announcer.basic_access", "discord_announcer.manage_configs"], raise_exception=True)
@require_POST
def send_latest(request: WSGIRequest) -> HttpResponse:
    """Post the newest sale or purchase, as the row says, of every active configuration once;
    the regular rhythm is not touched."""

    if not discord_bot_active():
        messages.error(request, _("AA-Discordbot is not installed, nothing can be posted."))

        return redirect("discord_announcer:index")

    if _cooling_down(request, "send_latest"):
        return redirect("discord_announcer:index")

    configs = AnnouncerConfig.objects.filter(is_active=True).select_related("corporation").order_by("name")

    if not configs:
        messages.info(request, _("There are no active configurations."))

    for config in configs:
        token = get_corp_transaction_token(config.corporation.corporation_id)

        if not token:
            messages.error(request, _missing_token(config))
            continue

        try:
            transaction = get_latest_transaction(
                config.corporation.corporation_id, config.division, config.posts_purchases, token=token
            )
        except Exception as error:
            messages.error(request, _describe_failure(config, token, error))
            continue

        if transaction is None:
            if config.posts_purchases:
                text = _("%(name)s: ESI returned no purchases for this wallet division.")
            else:
                text = _("%(name)s: ESI returned no sales for this wallet division.")

            messages.warning(request, text % {"name": config.name})
            continue

        made_at = f"{transaction.date:%Y-%m-%d %H:%M} EVE"

        # a station or type Corp Tools does not know is posted by its id, so
        # there is always something to post
        send_message_to_discord(
            messages=format_sales([transaction]),
            channel_id=config.channel_id,
            title=f"Latest {transaction_words(config)[1]}, {made_at}",
            source=describe_source(config),
        )

        if config.posts_purchases:
            text = _("%(name)s: posted the latest purchase (%(made_at)s).")
        else:
            text = _("%(name)s: posted the latest sale (%(made_at)s).")

        messages.success(request, text % {"name": config.name, "made_at": made_at})

    return redirect("discord_announcer:index")
