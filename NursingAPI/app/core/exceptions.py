# ---- Care services ----
class ServiceNotFoundError(Exception):
    pass


class ServiceAlreadyExistsError(Exception):
    pass


class ServiceNotAvailableError(Exception):
    pass


# ---- Areas ----
class AreaNotFoundError(Exception):
    pass


class AreaAlreadyExistsError(Exception):
    pass


# ---- Service requests ----
class RequestNotFoundError(Exception):
    pass


class InvalidStatusTransitionError(Exception):
    pass


# ---- Site settings ----
class SiteSettingsNotFoundError(Exception):
    pass


# ---- Auth ----
class InvalidCredentialsError(Exception):
    pass


class WrongCurrentPasswordError(Exception):
    pass


class NotAuthenticatedError(Exception):
    pass


class PermissionDeniedError(Exception):
    pass


class AdminUserNotFoundError(Exception):
    pass


# ---- Rate limiting ----
class RateLimitExceededError(Exception):
    def __init__(self, retry_after: int):
        super().__init__("Too many requests. Please try again later.")
        self.retry_after = retry_after
