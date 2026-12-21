import logging

import app.state
from app import security
from app.adapters import assets
from app.common_types import UserPrivileges
from app.errors import Error
from app.errors import ErrorCode
from app.models.users import Badge
from app.models.users import CustomBadge
from app.models.users import TournamentBadge
from app.models.users import User
from app.repositories import access_tokens
from app.repositories import clans
from app.repositories import identity_tokens
from app.repositories import irc_tokens
from app.repositories import lastfm_flags
from app.repositories import leaderboards
from app.repositories import messages
from app.repositories import password_recovery
from app.repositories import profile_backgrounds
from app.repositories import remember_tokens
from app.repositories import user_badges
from app.repositories import user_hwid_associations
from app.repositories import user_ip_associations
from app.repositories import user_relationships
from app.repositories import user_tournament_badges
from app.repositories import users


async def fetch_one_by_username(username: str) -> User | Error:
    user = await users.fetch_one_by_username(username)
    if user is None or not user.privileges & UserPrivileges.USER_PUBLIC:
        return Error(error_code=ErrorCode.NOT_FOUND, user_feedback="User not found.")

    followers = await user_relationships.fetch_follower_count_by_user_id(user.id)
    badges = await user_badges.fetch_all_by_user_id(user.id)
    tournament_badges = await user_tournament_badges.fetch_all_by_user_id(user.id)

    return User(
        id=user.id,
        username=user.username,
        username_aka=user.username_aka,
        created_at=user.created_at,
        latest_activity=user.latest_activity,
        userpage_content=user.userpage_content if user.userpage_allowed else None,
        country=user.country,
        clan_id=user.clan_id,
        followers=followers,
        favourite_mode=user.favourite_mode,
        play_style=user.play_style,
        badges=[
            Badge(
                id=badge.id,
                name=badge.name,
                icon=badge.icon,
                colour=badge.colour,
            )
            for badge in badges
        ],
        tournament_badges=[
            TournamentBadge(
                id=tournament_badge.id,
                name=tournament_badge.name,
                icon=tournament_badge.icon,
            )
            for tournament_badge in tournament_badges
        ],
        can_custom_badge=user.can_custom_badge,
        show_custom_badge=user.show_custom_badge,
        custom_badge=CustomBadge(
            name=user.custom_badge_name,
            icon=user.custom_badge_icon,
        ),
        silence_end=user.silence_end,
        silence_reason="",
    )


async def fetch_one_by_user_id(user_id: int) -> User | Error:
    user = await users.fetch_one_by_user_id(user_id)
    if user is None or not user.privileges & UserPrivileges.USER_PUBLIC:
        return Error(error_code=ErrorCode.NOT_FOUND, user_feedback="User not found.")

    followers = await user_relationships.fetch_follower_count_by_user_id(user.id)
    badges = await user_badges.fetch_all_by_user_id(user.id)
    tournament_badges = await user_tournament_badges.fetch_all_by_user_id(user.id)

    return User(
        id=user.id,
        username=user.username,
        username_aka=user.username_aka,
        created_at=user.created_at,
        latest_activity=user.latest_activity,
        userpage_content=user.userpage_content if user.userpage_allowed else None,
        country=user.country,
        clan_id=user.clan_id,
        followers=followers,
        favourite_mode=user.favourite_mode,
        play_style=user.play_style,
        badges=[
            Badge(
                id=badge.id,
                name=badge.name,
                icon=badge.icon,
                colour=badge.colour,
            )
            for badge in badges
        ],
        tournament_badges=[
            TournamentBadge(
                id=tournament_badge.id,
                name=tournament_badge.name,
                icon=tournament_badge.icon,
            )
            for tournament_badge in tournament_badges
        ],
        can_custom_badge=user.can_custom_badge,
        show_custom_badge=user.show_custom_badge,
        custom_badge=CustomBadge(
            name=user.custom_badge_name,
            icon=user.custom_badge_icon,
        ),
        silence_end=user.silence_end,
        silence_reason="",
    )


async def update_username(user_id: int, *, new_username: str) -> None | Error:
    if not security.validate_username(new_username):
        return Error(
            error_code=ErrorCode.BAD_REQUEST,
            user_feedback="Invalid or reserved username.",
        )

    user = await users.fetch_one_by_user_id(user_id)
    if user is None:
        return Error(
            error_code=ErrorCode.NOT_FOUND,
            user_feedback="User not found.",
        )

    # TODO: implement the one-free-name-change policy

    if not user.privileges & UserPrivileges.USER_DONOR:
        return Error(
            error_code=ErrorCode.INSUFFICIENT_PRIVILEGES,
            user_feedback="Only donor may change their usernames.",
        )

    exists = await users.username_is_taken(new_username)
    if exists:
        return Error(
            error_code=ErrorCode.CONFLICT,
            user_feedback="Username is already taken.",
        )

    await users.update_username(user_id, new_username)
    await app.state.redis.publish("api:change_username", str(user_id))
    return None


async def update_password(
    user_id: int,
    *,
    current_password: str,
    new_password: str,
) -> None | Error:
    user = await users.fetch_one_by_user_id(user_id)
    if user is None:
        return Error(
            error_code=ErrorCode.NOT_FOUND,
            user_feedback="User not found.",
        )

    if not security.validate_password_meets_requirements(new_password):
        return Error(
            error_code=ErrorCode.BAD_REQUEST,
            user_feedback="Password does not meet security requirements.",
        )

    if not security.check_osu_password(
        untrusted_password=current_password,
        hashed_password=user.hashed_password,
    ):
        return Error(
            error_code=ErrorCode.INCORRECT_CREDENTIALS,
            user_feedback="Incorrect password.",
        )

    hashed_password = security.hash_osu_password(new_password)
    await users.update_password(user_id, new_hashed_password=hashed_password)
    return None


async def update_email_address(
    user_id: int,
    *,
    current_password: str,
    new_email_address: str,
) -> None | Error:
    if not security.validate_email(new_email_address):
        return Error(
            error_code=ErrorCode.BAD_REQUEST,
            user_feedback="Please use a valid email address.",
        )

    user = await users.fetch_one_by_user_id(user_id)
    if user is None:
        return Error(
            error_code=ErrorCode.NOT_FOUND,
            user_feedback="User not found.",
        )

    if not security.check_osu_password(
        untrusted_password=current_password,
        hashed_password=user.hashed_password,
    ):
        return Error(
            error_code=ErrorCode.INCORRECT_CREDENTIALS,
            user_feedback="Incorrect password.",
        )

    await users.update_email_address(user_id, new_email_address)
    return None


async def fetch_total_registered_user_count() -> int:
    return await users.fetch_total_registered_user_count()


async def delete_one_by_user_id(user_id: int, /) -> None | Error:
    """\
    An anonymization process for user deletion, mainly implemented
    for the purpose of complying with GDPR, CCPA and other regulations.
    """
    # sql tables associated with users:
    # - [anonymize] users
    # - [leave as-is] users_stats
    # - [leave as-is] rx_stats
    # - [leave as-is] ap_stats
    # - [delete] ip_user
    # - [delete, unless restricted or banned] hw_user
    # - [leave as-is] user_badges
    # - [leave as-is] user_tourmnt_badges
    # - [leave as-is] user_achievements
    # - [transfer perms if owner & kick] clans
    # - [delete] identity_tokens
    # - [delete] irc_tokens
    # - [delete, unless restricted or banned] lastfm_flags
    # - [leave as-is] beatmaps_rating
    # - [leave as-is] clan_requests (empty?)
    # - [leave as-is] comments
    # - [leave as-is] matches
    # - [leave as-is] match_events
    # - [leave as-is] match_games
    # - [leave as-is] match_game_scores
    # - [TODO/financial] notifications
    # - [delete] password_recovery
    # - [leave as-is] patcher_detections
    # - [leave as-is] patcher_token_logs
    # - [delete] messages they sent
    # - [delete] profile_backgrounds (and the files)
    # - [TODO] rap_logs
    # - [delete] remember
    # - [leave as-is] reports
    # - [leave as-is] rework_queue
    # - [leave as-is] rework_scores
    # - [leave as-is] rework_stats
    # - [leave as-is] scheduled_bans
    # - [leave as-is] scores
    # - [leave as-is] scores_ap
    # - [leave as-is] scores_relax
    # - [leave as-is] scores_first
    # - [leave as-is] score_submission_logs
    # - [delete] tokens
    # - [leave as-is] user_relationships
    # - [leave as-is] user_beatmaps
    # - [leave as-is] user_favourites
    # - [leave as-is] user_profile_history
    # - [leave as-is] user_speedruns
    # - [leave as-is] user_tokens

    # misc.
    # - [anonymize] replay data for all scores
    # - [TODO] youtube uploads

    # PII to focus on:
    # - username / username aka
    # - email
    # - clan association
    # - linked discord, twitch & osu! accounts
    # - country
    # - (potetnailly) user notes
    # - (potentially) userpage content

    user = await users.fetch_one_by_user_id(user_id)
    if user is None:
        return Error(
            error_code=ErrorCode.NOT_FOUND,
            user_feedback="User not found.",
        )
    # Deleting can't be undone, so a staff account has to lose its privileges first, which the admin panel logs.
    if user.id == BOT_USER_ID or _is_staff(user):
        return Error(
            error_code=ErrorCode.CONFLICT,
            user_feedback="Staff accounts and the bot can't be deleted. Take away their staff privileges first.",
        )

    try:
        async with app.state.database.transaction():
            # staff may have banned them since they were read above
            user = await users.fetch_one_by_user_id(user_id, for_update=True)
            assert user is not None

            # deleting an account doesn't lift a restriction or ban
            was_banned = _is_restricted_or_banned(user)

            await _hand_over_clan(user)

            await access_tokens.delete_many_by_user_id(user_id)
            await remember_tokens.delete_many_by_user_id(user_id)
            await identity_tokens.delete_many_by_user_id(user_id)
            await irc_tokens.delete_many_by_user_id(user_id)
            await password_recovery.delete_many_by_user_id(user_id)

            await messages.delete_many_by_sender_id(user_id)

            await user_ip_associations.delete_many_by_user_id(user_id)
            if not was_banned:
                await user_hwid_associations.delete_many_by_user_id(user_id)
                await lastfm_flags.delete_many_by_user_id(user_id)

            # TODO: wipe or anonymize all replay data.
            #       probably a good idea to call scores-service

            # TODO: wipe all static content (screenshots, etc.)
            # TODO: potentially wipe youtube uploads

            await profile_backgrounds.delete_one_by_user_id(user_id)

            # last step of the process; remove all associated pii
            # TODO: split this to make it more clear what's being done
            #       at the usecase layer
            await users.anonymize_one_by_user_id(user_id, keep_ban_date=was_banned)

            # TODO: (technically required) anonymize data in data backups

        # other systems read the user from the database, so before the commit they
        # could still add them to leaderboards, or miss that they were deleted
        await leaderboards.remove_user(user_id, country=user.country)
        await app.state.redis.publish("peppy:ban", str(user_id))

        # The files last: if deleting the account fails, nothing is lost. These are found by the id, which stays, so
        # deleting the account again deletes them if this fails.
        await assets.delete_avatar_by_user_id(user_id)
        await assets.delete_profile_background_by_user_id(user_id)
    except Exception:
        logging.exception(
            "Failed to process GDPR/CCPA user deletion request",
            extra={"user_id": user_id},
        )
        return Error(
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            user_feedback="Failed to process user deletion request.",
        )

    logging.info(
        "Successfully processed GDPR/CCPA user deletion request",
        # NOTE: intentionally not logging any pii
        extra={"user_id": user_id},
    )
    return None


BOT_USER_ID = 999

# What players, supporters and accounts pending verification have. Every other privilege is staff's.
_PLAYER_PRIVILEGES = (
    UserPrivileges.USER_PUBLIC
    | UserPrivileges.USER_NORMAL
    | UserPrivileges.USER_DONOR
    | UserPrivileges.USER_PENDING_VERIFICATION
    | UserPrivileges.USER_PREMIUM
)


def _is_staff(user: users.User) -> bool:
    return bool(user.privileges & ~_PLAYER_PRIVILEGES)


def _is_restricted_or_banned(user: users.User) -> bool:
    return not user.privileges & (
        UserPrivileges.USER_PUBLIC | UserPrivileges.USER_PENDING_VERIFICATION
    )


def _is_normal_player(user: users.User) -> bool:
    required = UserPrivileges.USER_PUBLIC | UserPrivileges.USER_NORMAL
    return user.privileges & required == required


async def _hand_over_clan(user: users.User) -> None:
    """Give the user's clan to another member, or delete it if there is none."""
    if not user.clan_id:
        return None

    clan = await clans.fetch_one_by_clan_id(user.clan_id)
    if clan is None or clan.owner != user.id:
        return None

    other_members = [
        member
        for member in await users.fetch_many_by_clan_id(user.clan_id)
        if member.id != user.id
    ]
    if not other_members:
        await clans.delete_one_by_clan_id(user.clan_id)
        return None

    # XXX: heuristic; clan join date would be better
    #      but it is not something we currently store
    new_owner = max(
        other_members,
        key=lambda u: (_is_normal_player(u), u.latest_activity),
    )
    await clans.update_owner(user.clan_id, new_owner.id)
    return None
