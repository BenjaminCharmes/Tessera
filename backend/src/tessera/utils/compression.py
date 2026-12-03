"""Gzip compression of HTTP responses that leaves images untouched (ticket-1082)."""
from starlette.datastructures import Headers
from starlette.middleware.gzip import GZipMiddleware, GZipResponder, IdentityResponder
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Une image est déjà compressée : la repasser en gzip coûte sans rien gagner.
# Starlette n'exclut que `text/event-stream`, sans réglage pour en ajouter.
EXCLUDED_PREFIXES: tuple[str, ...] = ("image/",)


def is_excluded(message: Message) -> bool:
    """Tell whether a response start message announces an excluded content type."""
    if message["type"] != "http.response.start":
        return False
    content_type = Headers(raw=message["headers"]).get("content-type", "")
    return content_type.startswith(EXCLUDED_PREFIXES)


class ImageSafeIdentityResponder(IdentityResponder):
    """Identity responder that never touches an excluded content type."""

    async def send_with_compression(self, message: Message) -> None:
        """Mark excluded responses before Starlette decides on compression."""
        await super().send_with_compression(message)
        if is_excluded(message):
            self.content_type_is_excluded = True


class ImageSafeGZipResponder(GZipResponder):
    """Gzip responder that never compresses an excluded content type."""

    async def send_with_compression(self, message: Message) -> None:
        """Mark excluded responses before Starlette decides on compression."""
        await super().send_with_compression(message)
        if is_excluded(message):
            self.content_type_is_excluded = True


class ImageSafeGZipMiddleware(GZipMiddleware):
    """`GZipMiddleware` that leaves `image/*` responses as they are.

    WebSockets pass through untouched: the middleware only handles `http` scopes.
    """

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pick the responder the way Starlette does, with image-safe ones."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        responder: ASGIApp
        if "gzip" in Headers(scope=scope).get("Accept-Encoding", ""):
            responder = ImageSafeGZipResponder(self.app, self.minimum_size, compresslevel=self.compresslevel)
        else:
            responder = ImageSafeIdentityResponder(self.app, self.minimum_size)
        await responder(scope, receive, send)
