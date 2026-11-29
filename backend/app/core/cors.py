"""Global CORS wrapper for FastAPI, including framework-generated 500 responses."""

from starlette.middleware.cors import CORSMiddleware


def wrap_with_global_cors(app, *, allow_origins, allow_origin_regex):
    """Wrap the complete ASGI application so CORS also covers unhandled errors.

    CORS installed with ``add_middleware`` sits inside Starlette's
    ``ServerErrorMiddleware``. Unhandled exceptions are converted to 500
    responses outside that CORS layer. This outer wrapper adds the policy to
    normal and framework-generated error responses alike.
    """
    wrapped_app = CORSMiddleware(
        app=app,
        allow_origins=allow_origins,
        allow_origin_regex=allow_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Token-Invalid"],
    )

    # Keep FastAPI testing and dependency-override hooks available on the
    # exported ASGI wrapper. These point to the underlying app's objects.
    wrapped_app.router = app.router
    wrapped_app.dependency_overrides = app.dependency_overrides
    wrapped_app.state = app.state
    return wrapped_app
