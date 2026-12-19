"""
EML SENTINEL ONBOARDING PACKAGE
"""

try:
    from .profile import UserProfile
except ModuleNotFoundError:
    UserProfile = None
from .onboarding import OnboardingManager

__all__ = [
    "UserProfile",
    "OnboardingManager",
]

