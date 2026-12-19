"""
EML SENTINEL ONBOARDING PACKAGE
"""

try:
    from .profile import UserProfile
except ModuleNotFoundError:
    UserProfile = None
try:
    from .onboarding import OnboardingManager
except ImportError:
    OnboardingManager = None

__all__ = [
    "UserProfile",
    "OnboardingManager",
]

